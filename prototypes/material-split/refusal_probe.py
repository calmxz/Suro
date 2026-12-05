"""The refusal probe of issue 43: read the refusal category of Haiku 5.5 on the flea questions.

In the criterion test (critfix.py), Haiku 5.5 at high effort refused 45 of its 66 requests on the two quiz
questions of the concept C4 of the material black-death. That test saved no refusal category. This probe sends
five of those requests again, one at a time and not in a batch, and saves the stop reason and the stop details
of each reply.

    python refusal_probe.py          the picks and the worst cost, with no call
    python refusal_probe.py --go     the five calls
    python refusal_probe.py --batch     the same five requests through the Batch API
    python refusal_probe.py --collect   wait for the batch and save its replies

The cost limit is MAX_USD. MAX_TOKENS caps the output of a call, so the worst cost of a call is known before
it runs, and the probe stops before a call that could pass the limit.
"""
import json
import sys
import time

import anthropic

import split as S
import critfix as C

OUT = S.HERE / "results" / "refusal-probe"
MODEL, EFFORT, VARIANT = "claude-haiku-5-5", "high", "v4"      # v4 is the adopted judge prompt
MAX_TOKENS = 2000                    # the longest Haiku reply of the criterion test had 1,522 tokens
MAX_USD = 0.01                       # the owner's ceiling of 2026-12-05 for this probe
INPUT_BOUND = 2000                   # the longest Haiku request of the criterion test had 1,505 tokens
PICKS = [("C4.q1", "core"), ("C4.q2", "core"), ("C4.q1", "side_error"), ("C4.q2", "side_error"), ("C4.q1", "repeat")]


def worst_usd():
    p = S.PRICES[MODEL]
    return (INPUT_BOUND * p["in"] + MAX_TOKENS * p["out"]) / 1e6


def earlier(qid, kind):
    """What the criterion test got for this request: the stop reasons of its runs."""
    rows = [json.loads(line) for line in open(C.OUT / "judge1.jsonl", encoding="utf-8") if line.strip()]
    return [r["stop_reason"] for r in rows if r["model"] == MODEL and r["arm"] == VARIANT
            and r["material"] == "black-death" and r["qid"] == qid and r["kind"] == kind]


def spent_so_far():
    ledger = OUT / "ledger.jsonl"
    if not ledger.exists():
        return 0.0
    return sum(json.loads(line)["usd"] for line in open(ledger, encoding="utf-8") if line.strip())


def batch_send(client, picks):
    """The same five requests through the Batch API, at half the price."""
    if spent_so_far() + worst_usd() * 0.5 * len(picks) > MAX_USD:
        sys.exit("[ERROR] the batch could pass the limit")
    requests = []
    for i, a in enumerate(picks):
        params = C.judge_params(VARIANT, MODEL, EFFORT, a)
        params["max_tokens"] = MAX_TOKENS
        requests.append({"custom_id": "p%d" % i, "params": params})
    batch = client.messages.batches.create(requests=requests)
    with open(OUT / "batch.json", "w", encoding="utf-8") as f:
        json.dump({"id": batch.id}, f)
    print("[OK] batch %s sent, %d requests" % (batch.id, len(requests)))


def batch_collect(client, picks):
    """Wait for the batch, at most 55 minutes, and save one row for each reply."""
    info = json.load(open(OUT / "batch.json", encoding="utf-8"))
    for _ in range(110):
        batch = client.messages.batches.retrieve(info["id"])
        if batch.processing_status == "ended":
            break
        time.sleep(30)
    else:
        sys.exit("[ERROR] the batch has not ended, status %s" % batch.processing_status)
    total = 0.0
    with open(OUT / "probe_batch.jsonl", "w", encoding="utf-8") as f:
        for entry in client.messages.batches.results(info["id"]):
            a = picks[int(entry.custom_id[1:])]
            row = C.row_of(VARIANT, MODEL, EFFORT, "probe-batch", a)
            if entry.result.type != "succeeded":
                row.update(result=entry.result.type)
                print("[skip] %s %s -> %s" % (a["qid"], a["kind"], entry.result.type))
            else:
                msg = entry.result.message
                cost = S.record("refusal-probe-batch", MODEL, msg.usage, {"effort": EFFORT, "arm": VARIANT}, factor=0.5)
                total += cost["usd"]
                whole = msg.to_dict() if hasattr(msg, "to_dict") else msg.model_dump()
                row.update(id=msg.id, stop_reason=msg.stop_reason, stop_details=whole.get("stop_details"),
                           usage=cost["usage"], usd=cost["usd"], blocks=[b.type for b in msg.content])
                print("[OK] %s %s -> %s, details %s, usage %s, $%.5f"
                      % (a["qid"], a["kind"], msg.stop_reason, json.dumps(row["stop_details"]), cost["usage"], cost["usd"]))
            f.write(json.dumps(row) + "\n")
    print("[done] $%.5f by the token counts, $%.5f for the whole probe" % (total, spent_so_far()))


def main():
    answers ={(a["qid"], a["kind"]): a for a in C.answers() if a["material"] == "black-death"}
    picks = [answers[p] for p in PICKS]
    print("[plan] %d calls, worst cost $%.4f each, $%.4f together, limit $%.2f"
          % (len(picks), worst_usd(), worst_usd() * len(picks), MAX_USD))
    for a in picks:
        print("[plan] %s %s, in the criterion test: %s" % (a["qid"], a["kind"], earlier(a["qid"], a["kind"])))
    if not {"--go", "--batch", "--collect"} & set(sys.argv):
        return
    OUT.mkdir(parents=True, exist_ok=True)
    S.LEDGER = OUT / "ledger.jsonl"
    S.load_env()
    client = anthropic.Anthropic()
    if "--batch" in sys.argv:
        return batch_send(client, picks)
    if "--collect" in sys.argv:
        return batch_collect(client, picks)
    total = 0.0
    with open(OUT / "probe.jsonl", "a", encoding="utf-8") as f:
        for a in picks:
            if total + worst_usd() > MAX_USD:
                print("[stop] the next call could pass the limit")
                break
            params = C.judge_params(VARIANT, MODEL, EFFORT, a)
            params["max_tokens"] = MAX_TOKENS
            msg = client.messages.create(**params)
            cost = S.record("refusal-probe", MODEL, msg.usage, {"effort": EFFORT, "arm": VARIANT})
            total += cost["usd"]
            whole = msg.to_dict() if hasattr(msg, "to_dict") else msg.model_dump()
            row = C.row_of(VARIANT, MODEL, EFFORT, "probe", a)
            row.update(id=msg.id, stop_reason=msg.stop_reason, stop_details=whole.get("stop_details"),
                       usage=cost["usage"], usd=cost["usd"], blocks=[b.type for b in msg.content])
            f.write(json.dumps(row) + "\n")
            f.flush()
            print("[OK] %s %s -> %s, details %s, usage %s, $%.5f"
                  % (a["qid"], a["kind"], msg.stop_reason, json.dumps(row["stop_details"]), cost["usage"], cost["usd"]))
    print("[done] $%.5f by the token counts" % total)


if __name__ == "__main__":
    main()
