"""PROTOTYPE, throwaway. Step 2 of the judge model test, and the reading of the disputed answers.

Step 1 changed two things at once: it added the quote, and it added a rule against copies. Step 2 holds the rule
fixed, in a narrower form (word-for-word copies only), and changes the passage:

  quote_n  the saved quote, with the narrow copy rule
  page_n   the full text of the pages of the concept, with the narrow copy rule

Both run on Sonnet 5.5 at low and on Haiku 5.5 at high, with three verdicts, on every answer of step 1.

The arbiter: Fable 5.2 at medium effort reads each answer on which the nine settings of step 1 did not agree.
It gets the pages, the question, and the answer. It does not get the mastery criterion, the answer type, or a verdict.

  python judgestep2.py count
  python judgestep2.py submit     (add --go to send the batch)
  python judgestep2.py collect
"""
import argparse
import functools
import json
import sys

import anthropic
import pypdf

import split as S
import judgemodel as J

OUT = J.OUT
SETTINGS = [("claude-sonnet-5-5", "low"), ("claude-haiku-5-5", "high")]
ARBITER = "claude-fable-5-2"
S.PRICES[ARBITER] = {"in": 8.00, "out": 40.00, "read": 0.20}

PASSAGE_N = """
The passage is the part of the material that teaches the concept. Use it to check whether each statement in the answer is correct. A statement that agrees with the passage is correct, also when the question did not ask for it.

The learner must answer in their own words. An answer that copies a sentence or more of the passage word for word does not get move_on. An answer in the learner's own wording is not a copy, also when it is short and uses the same terms as the passage.
"""

ARBITER_SYSTEM = """A tutor asked an adult learner a question about a study material. You get the pages of the material, the question, and the learner's answer.

Check the answer against the pages. Fill these fields.
- correct: true if every statement in the answer is correct by the pages. false if a statement is wrong.
- answers_question: true if the answer gives everything that the question asks for. false if it leaves out a part that the question asks for.
- own_words: false if the answer copies a sentence or more of the pages word for word. true otherwise.
- note: one sentence that names the wrong statement or the missing part. Write "Nothing" if there is none."""

ARBITER_SCHEMA = {
    "type": "object",
    "properties": {"correct": {"type": "boolean"}, "answers_question": {"type": "boolean"},
                   "own_words": {"type": "boolean"}, "note": {"type": "string"}},
    "required": ["correct", "answers_question", "own_words", "note"], "additionalProperties": False,
}


@functools.lru_cache(None)
def reader(material):
    return pypdf.PdfReader(str(S.HERE / S.MATERIALS[material]))


@functools.lru_cache(None)
def pages_text(material, pages):
    return "\n\n".join("[page %d]\n%s" % (p, reader(material).pages[p - 1].extract_text()) for p in pages)


def page_of(a):
    return pages_text(a["material"], tuple(J.concept_map(a["material"])[a["concept"]]["pages"]))


def system():
    return J.HEAD + PASSAGE_N + J.REASON + J.THREE


def user_text(a, passage):
    return "Concept: %s\n\n<passage>\n%s\n</passage>\n\nThe tutor asked: %s\n\n<criterion>\n%s\n</criterion>\n\nThe learner answered:\n<answer>\n%s\n</answer>" % (
        a["name"], passage, a["question"], a["criterion"], a["answer"])


def requests():
    out = []
    all_answers = J.answers()
    for arm in ("quote_n", "page_n"):
        for model, effort in SETTINGS:
            for a in all_answers:
                row = {"arm": arm, "model": model, "effort": effort, "run": 1, "material": a["material"], "qid": a["qid"],
                       "kind": a["kind"], "ckind": a["ckind"], "qtype": a["qtype"]}
                out.append((row, {
                    "model": model, "max_tokens": 16000, "system": system(),
                    "messages": [{"role": "user", "content": user_text(a, a["quote"] if arm == "quote_n" else page_of(a))}],
                    "output_config": {"effort": effort, "format": {"type": "json_schema", "schema": J.schema(3)}}}))
    disputed = {(d["material"], d["qid"], d["kind"]) for d in S.read_json(OUT / "disputed.json")}
    for a in all_answers:
        if (a["material"], a["qid"], a["kind"]) in disputed:
            row = {"arm": "arbiter", "model": ARBITER, "effort": "medium", "run": 1, "material": a["material"],
                   "qid": a["qid"], "kind": a["kind"], "ckind": a["ckind"], "qtype": a["qtype"]}
            out.append((row, {
                "model": ARBITER, "max_tokens": 16000, "system": ARBITER_SYSTEM,
                "messages": [{"role": "user", "content": "<pages>\n%s\n</pages>\n\nThe tutor asked: %s\n\nThe learner answered:\n<answer>\n%s\n</answer>" % (
                    page_of(a), a["question"], a["answer"])}],
                "output_config": {"effort": "medium", "format": {"type": "json_schema", "schema": ARBITER_SCHEMA}}}))
    return out


def estimate(row, params):
    """USD for one request in a batch: about 4 characters for each input token, and the output of step 1."""
    p = S.PRICES[row["model"]]
    tokens_in = (len(params["system"]) + len(params["messages"][0]["content"])) / 4 + 150
    tokens_out = {"claude-sonnet-5-5": 90, "claude-haiku-5-5": 450, ARBITER: 900}[row["model"]]
    return (tokens_in * p["in"] + tokens_out * p["out"]) / 1e6 / 2


def cmd_count(client, args):
    reqs = requests()
    total = 0.0
    for key in sorted({(r["arm"], r["model"]) for r, _ in reqs}):
        mine = [(r, p) for r, p in reqs if (r["arm"], r["model"]) == key]
        usd = sum(estimate(r, p) for r, p in mine)
        total += usd
        print("%-8s %-18s %4d requests, about $%.2f" % (key[0], key[1], len(mine), usd))
    print("step 2: %d requests, about $%.2f as a batch, $%.2f with a 15%% margin." % (len(reqs), total, total * 1.15))
    print("The ledger is at $%.2f, and the limit is $%.2f." % (S.spent(), J.MAX_USD))
    return reqs, total


def cmd_submit(client, args):
    bfile = OUT / "batch2.json"
    if bfile.exists():
        sys.exit("[skip] %s exists." % bfile.name)
    reqs, total = cmd_count(client, args)
    if S.spent() + total * 1.15 > J.MAX_USD:
        sys.exit("[ERROR] the estimate with a 15% margin passes the limit. Nothing was sent.")
    if not args.go:
        sys.exit("Nothing was sent. Add --go to send the batch.")
    index, batch_requests = {}, []
    for row, params in reqs:
        cid = "s%05d" % len(batch_requests)
        index[cid] = row
        batch_requests.append({"custom_id": cid, "params": params})
    batch = client.messages.batches.create(requests=batch_requests)
    S.write_json(bfile, {"id": batch.id, "index": index})
    print("[OK] sent batch", batch.id)


def cmd_collect(client, args):
    bfile = OUT / "batch2.json"
    info = S.read_json(bfile)
    batch = client.messages.batches.retrieve(info["id"])
    print("status:", batch.processing_status, batch.request_counts)
    if batch.processing_status != "ended" or info.get("collected"):
        return
    with open(OUT / "judge2.jsonl", "a", encoding="utf-8") as f:
        for entry in client.messages.batches.results(info["id"]):
            row = dict(info["index"][entry.custom_id])
            if entry.result.type == "succeeded":
                msg = entry.result.message
                cost = S.record("step2-batch", row["model"], msg.usage, {"effort": row["effort"], "arm": row["arm"]}, factor=0.5)
                row.update(usd=cost["usd"], stop_reason=msg.stop_reason)
                if msg.stop_reason == "end_turn":
                    row.update(json.loads(next(b.text for b in msg.content if b.type == "text")))
            else:
                row["error"] = entry.result.type
            f.write(json.dumps(row) + "\n")
    info["collected"] = True
    S.write_json(bfile, info)
    print("[OK] collected. The ledger is at about $%.2f" % S.spent())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["count", "submit", "collect"])
    ap.add_argument("--go", action="store_true")
    args = ap.parse_args()
    client = None
    if args.cmd != "count":
        S.load_env()
        client = anthropic.Anthropic()
    {"count": cmd_count, "submit": cmd_submit, "collect": cmd_collect}[args.cmd](client, args)


if __name__ == "__main__":
    main()
