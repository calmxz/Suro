"""PROTOTYPE. Does an Opus 5.5 advisor make Sonnet 5.5 write better mastery criteria?

Sonnet 5.5 keeps its own concepts and questions. With the advisor tool, it writes the route B criteria again.
The same test answers and the same judge then compare the two sets of criteria.

  python advisor.py criteria econ-short     # paid: Sonnet 5.5 with an Opus 5.5 advisor writes the criteria
  python advisor.py judge-submit            # shows the cost of the judge batch. Add --go to send it.
  python advisor.py judge-collect
  python advisor.py baseline                # paid: the 40 answers of the first judge test, with the new criteria
  python advisor.py score

The folder _baseline_src holds concepts.json, cases.json, and key.json of prototypes/mastery-judge.
"""
import collections
import json
import sys

import anthropic

import split as S

MODEL, ADVISOR, MAX_USD = "claude-sonnet-5-5", "claude-opus-5-5", 14.50
BASE = S.HERE / "_baseline_src"
BASE_MATERIAL = {"econ-short": "short", "econ-long": "long"}
JUDGES = [("claude-sonnet-5-5", "low"), ("claude-sonnet-5-5", "medium"), ("claude-sonnet-5-5", "high"),
          ("claude-opus-5-5", "medium"), ("claude-opus-5-5", "high")]

NUDGE = """

You have an advisor tool. The advisor is a stronger model, and it reads the material and this whole request. Call the advisor once, before you write anything. Use its advice on two points: which single claim is the core idea of each concept, and what to leave out of each criterion. Then write the reply."""


def adv_path(material):
    return S.RESULTS / ("criteria_adv_%s_%s.json" % (MODEL, material))


def usd_of(u, model, factor=1.0):
    p = S.PRICES[model]
    get = lambda k: (u.get(k) if isinstance(u, dict) else getattr(u, k, 0)) or 0
    return factor * (get("input_tokens") * p["in"] + get("cache_creation_input_tokens") * p["in"] * 1.25
                     + get("cache_read_input_tokens") * p["read"] + get("output_tokens") * p["out"]) / 1e6


def ledger(row):
    with open(S.LEDGER, "a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


def criteria(client, material):
    S.check_budget(MAX_USD)
    ids = S.read_json(S.RESULTS / "files.json")
    listing = [{"id": c["id"], "name": c["name"], "question": c["question"]}
               for c in S.concepts_of(S.read_json(S.split_path(MODEL, material)))]
    # The 4 concepts of the first judge test for this material ride along, so that no second call reads the material.
    listing += [{"id": c["id"], "name": c["name"], "question": c["question"]}
                for c in S.read_json(BASE / "concepts.json")["concepts"] if c["material"] == BASE_MATERIAL[material]]
    messages = [{"role": "user", "content": [
        S.doc_block(ids[material]),
        {"type": "text", "text": S.CRITERIA_SYSTEM + NUDGE + "\n\nThe concepts:\n" + json.dumps(listing, indent=1)}]}]
    executor, advisor_usd, consults, advisor_tokens = 0.0, 0.0, 0, []
    while True:
        with client.beta.messages.stream(
            model=MODEL, max_tokens=48000, system=S.COMMON_SYSTEM, messages=messages,
            betas=["advisor-tool-2026-03-01"],
            tools=[{"type": "advisor_20260301", "name": "advisor", "model": ADVISOR, "max_uses": 2}],
            output_config={"effort": "high", "format": {"type": "json_schema", "schema": S.CRITERIA_SCHEMA}},
        ) as stream:
            msg = stream.get_final_message()
        executor += usd_of(msg.usage, MODEL)
        for it in (getattr(msg.usage, "iterations", None) or []):
            kind = it.get("type") if isinstance(it, dict) else getattr(it, "type", "")
            if kind == "advisor_message":
                consults += 1
                advisor_usd += usd_of(it, ADVISOR)
                get = lambda k: (it.get(k) if isinstance(it, dict) else getattr(it, k, 0)) or 0
                advisor_tokens.append({"input": get("input_tokens"), "read": get("cache_read_input_tokens"),
                                       "output": get("output_tokens")})
        if msg.stop_reason != "pause_turn":
            break
        messages.append({"role": "assistant", "content": msg.content})
    ledger({"step": "advisor-criteria", "model": MODEL, "material": material, "usd": round(executor + advisor_usd, 5),
            "executor_usd": round(executor, 5), "advisor_usd": round(advisor_usd, 5), "consults": consults,
            "advisor_tokens": advisor_tokens})
    print("%s: %s, consults %d, Sonnet $%.3f, Opus advisor $%.3f, advisor tokens %s" % (
        material, msg.stop_reason, consults, executor, advisor_usd, advisor_tokens))
    if msg.stop_reason != "end_turn":
        sys.exit("[ERROR] the call stopped with %s" % msg.stop_reason)
    S.write_json(adv_path(material), json.loads([b.text for b in msg.content if b.type == "text"][-1]))


def cases():
    """The same concepts and answers as route B of the Sonnet split, with the advisor criteria."""
    out = []
    for material in BASE_MATERIAL:
        if not adv_path(material).exists():
            continue
        crit = {c["id"]: c["mastery_criterion"] for c in S.read_json(adv_path(material))["concepts"]}
        concepts = {c["id"]: c for c in S.concepts_of(S.read_json(S.split_path(MODEL, material)))}
        answers = {a["id"]: a for a in S.read_json(S.RESULTS / ("answers_%s_%s.json" % (MODEL, material)))["answers"]}
        for k in S.judge_cases(MODEL, "B", 6):
            if k["material"] != material:
                continue
            c = concepts[k["concept"]]
            out.append({"material": material, "concept": c["id"], "kind": k["kind"],
                        "text": "Concept: %s\n\nThe tutor asked: %s\n\n<criterion>\n%s\n</criterion>\n\n"
                                "The learner answered:\n<answer>\n%s\n</answer>" % (
                                    c["name"], c["question"], crit[c["id"]], answers[c["id"]][k["kind"]])})
    return out


def judge_submit(client, go):
    index, requests, estimate = {}, [], 0.0
    for model, effort in JUDGES:
        for k in cases():
            cid = "d%05d" % len(requests)
            index[cid] = {"file": S.judge_file(MODEL, "D", model, effort).name, "model": model, "effort": effort,
                          "material": k["material"], "concept": k["concept"], "kind": k["kind"]}
            requests.append({"custom_id": cid, "params": {
                "model": model, "max_tokens": 16000, "system": S.JUDGE_SYSTEM,
                "messages": [{"role": "user", "content": k["text"]}],
                "output_config": {"effort": effort, "format": {"type": "json_schema", "schema": S.JUDGE_SCHEMA}}}})
            estimate += S.PILOT_USD[(model, effort)] / 2
    print("%d judgments, about $%.2f as a batch. The ledger is at $%.2f, and the limit is $%.2f." % (
        len(requests), estimate, S.spent(), MAX_USD))
    if S.spent() + estimate * 1.15 > MAX_USD:
        sys.exit("[ERROR] the estimate with a 15%% margin passes the limit. Nothing was sent.")
    if not go:
        sys.exit("Nothing was sent. Add --go to send the batch.")
    batch = client.messages.batches.create(requests=requests)
    S.write_json(S.RESULTS / "batch.json", {"id": batch.id, "index": index})
    print("[OK] sent batch", batch.id)


def baseline(client):
    concepts = {c["id"]: c for c in S.read_json(BASE / "concepts.json")["concepts"]}
    crit = {}
    for material in BASE_MATERIAL:
        crit.update({c["id"]: c["mastery_criterion"] for c in S.read_json(adv_path(material))["concepts"]})
    out = S.RESULTS / "baseline_judge.jsonl"
    for case in S.read_json(BASE / "cases.json"):
        S.check_budget(MAX_USD)
        c = concepts[case["concept"]]
        text = ("Concept: %s\n\nThe tutor asked: %s\n\n<criterion>\n%s\n</criterion>\n\n"
                "The learner answered:\n<answer>\n%s\n</answer>" % (c["name"], c["question"], crit[c["id"]], case["explanation"]))
        resp = client.messages.create(
            model=MODEL, max_tokens=16000, system=S.JUDGE_SYSTEM, messages=[{"role": "user", "content": text}],
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": S.JUDGE_SCHEMA}})
        S.record("baseline-judge", MODEL, resp.usage)
        row = {"case": case["id"], "concept": c["id"], "source": "advisor"}
        row.update(json.loads(next(b.text for b in resp.content if b.type == "text")))
        with open(out, "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
    print("the ledger is at about $%.2f" % S.spent())


def score():
    words = lambda t: len(t.split())
    for material in BASE_MATERIAL:
        if not adv_path(material).exists():
            continue
        b = {c["id"]: c["mastery_criterion"] for c in S.read_json(S.RESULTS / ("criteria_%s_%s.json" % (MODEL, material)))["concepts"]}
        d = {c["id"]: c["mastery_criterion"] for c in S.read_json(adv_path(material))["concepts"] if c["id"] in b}
        print("%s: words in a criterion, Sonnet alone %.0f, with advisor %.0f" % (
            material, sum(map(words, b.values())) / len(b), sum(words(d[k]) for k in d) / len(d)))
    print("\n%-34s %-12s %-12s %-12s" % ("judge", "full ok", "core ok", "wrong MoveOn"))
    for model, effort in JUDGES:
        for route in ("B", "D"):
            path = S.judge_file(MODEL, route, model, effort)
            if not path.exists():
                continue
            keys = {(k["material"], k["concept"]) for k in cases()}
            seen = {}
            for line in path.read_text(encoding="utf-8").splitlines():
                r = json.loads(line)
                if "verdict" in r and (r["material"], r["concept"]) in keys:
                    seen[(r["material"], r["concept"], r["kind"])] = r["verdict"] == "move_on"
            by = collections.defaultdict(list)
            for (m, c, kind), ok in seen.items():
                by[kind].append(ok)
            frac = lambda k: "%d/%d" % (sum(by[k]), len(by[k]))
            print("%-34s %-12s %-12s %-12s" % (
                "%s %s, %s" % (model[7:], effort, "Sonnet alone" if route == "B" else "with advisor"),
                frac("full"), frac("core"), frac("flawed")))
    out = S.RESULTS / "baseline_judge.jsonl"
    want = {k: v["intended"] for k, v in S.read_json(BASE / "key.json")["cases"].items()}
    rows = [json.loads(l) for l in out.read_text(encoding="utf-8").splitlines()]
    print()
    for source in ("hand", "model", "advisor"):
        mine = [r for r in rows if r["source"] == source]
        if not mine:
            continue
        gap = [r for r in mine if want[r["case"]] != "move_on"]
        ok = [r for r in mine if want[r["case"]] == "move_on"]
        print("%-8s same as the key %d/%d | wrong Move on %d/%d (%s) | Move on denied %d/%d (%s)" % (
            source, sum(r["verdict"] == want[r["case"]] for r in mine), len(mine),
            sum(r["verdict"] == "move_on" for r in gap), len(gap),
            " ".join(r["case"] for r in gap if r["verdict"] == "move_on"),
            sum(r["verdict"] != "move_on" for r in ok), len(ok),
            " ".join(r["case"] for r in ok if r["verdict"] != "move_on")))
    print("the ledger is at about $%.2f" % S.spent())


if __name__ == "__main__":
    S.load_env()
    cmd = sys.argv[1]
    if cmd == "score":
        score()
    elif cmd == "criteria":
        criteria(anthropic.Anthropic(), sys.argv[2])
    elif cmd == "judge-submit":
        judge_submit(anthropic.Anthropic(), "--go" in sys.argv)
    elif cmd == "judge-collect":
        S.cmd_batch_collect(anthropic.Anthropic(), None)
    elif cmd == "baseline":
        baseline(anthropic.Anthropic())
