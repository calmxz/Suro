"""PROTOTYPE. Compare a model-written mastery criterion with the hand-written checklist of the first judge test.

It uses the 8 concepts, the 40 answers, and the key of prototypes/mastery-judge. Give the path of that folder:
  python baseline.py <folder> criteria     # paid: Sonnet 5.5 writes a route B criterion for the 8 questions
  python baseline.py <folder> judge        # paid: Sonnet 5.5 at low effort judges the 40 answers with each criterion
  python baseline.py <folder> score
"""
import collections
import json
import pathlib
import sys

import anthropic

import split as S

FOLDER = pathlib.Path(sys.argv[1])
MODEL, EFFORT, MAX_USD = "claude-sonnet-5-5", "low", 12.50
OUT = S.RESULTS / "baseline_judge.jsonl"
FILES = {"short": "econ-short", "long": "econ-long"}


def load():
    doc = S.read_json(FOLDER / "concepts.json")
    return doc["concepts"], S.read_json(FOLDER / "cases.json"), S.read_json(FOLDER / "key.json")["cases"]


def hand_written(concept):
    # The owner dropped the "own words" rule on 2026-12-01, so that line of the checklist is left out.
    return " ".join(m for m in concept["must_have"] if "own words" not in m)


def criteria(client):
    concepts, _, _ = load()
    ids = S.read_json(S.RESULTS / "files.json")
    for material, name in FILES.items():
        S.check_budget(MAX_USD)
        listing = [{"id": c["id"], "name": c["name"], "question": c["question"]} for c in concepts if c["material"] == material]
        content = [S.doc_block(ids[name]), {"type": "text", "text": "The concepts:\n" + json.dumps(listing, indent=1)}]
        S.write_json(S.RESULTS / ("baseline_criteria_%s.json" % material),
                     S.big_call(client, "baseline-criteria", MODEL, "high", S.CRITERIA_SYSTEM, content,
                                S.CRITERIA_SCHEMA, {"material": name}))


def judge(client):
    concepts, cases, _ = load()
    by_id = {c["id"]: c for c in concepts}
    written = {}
    for material in FILES:
        for c in S.read_json(S.RESULTS / ("baseline_criteria_%s.json" % material))["concepts"]:
            written[c["id"]] = c["mastery_criterion"]
    for case in cases:
        c = by_id[case["concept"]]
        for source, crit in (("hand", hand_written(c)), ("model", written[c["id"]])):
            S.check_budget(MAX_USD)
            text = ("Concept: %s\n\nThe tutor asked: %s\n\n<criterion>\n%s\n</criterion>\n\n"
                    "The learner answered:\n<answer>\n%s\n</answer>" % (c["name"], c["question"], crit, case["explanation"]))
            resp = client.messages.create(
                model=MODEL, max_tokens=16000, system=S.JUDGE_SYSTEM, messages=[{"role": "user", "content": text}],
                output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": S.JUDGE_SCHEMA}})
            S.record("baseline-judge", MODEL, resp.usage)
            row = {"case": case["id"], "concept": c["id"], "source": source}
            row.update(json.loads(next(b.text for b in resp.content if b.type == "text")))
            with open(OUT, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
    print("the ledger is at about $%.2f" % S.spent())


def score():
    _, _, key = load()
    want = {k["id"]: k["verdict"] for k in key} if isinstance(key, list) else {k: (v["intended"] if isinstance(v, dict) else v) for k, v in key.items()}
    rows = [json.loads(l) for l in OUT.read_text(encoding="utf-8").splitlines()]
    for source in ("hand", "model"):
        mine = [r for r in rows if r["source"] == source]
        gap = [r for r in mine if want[r["case"]] != "move_on"]
        ok = [r for r in mine if want[r["case"]] == "move_on"]
        print("%-5s exact match %d/%d | wrong Move on %d/%d | Move on denied %d/%d" % (
            source, sum(r["verdict"] == want[r["case"]] for r in mine), len(mine),
            sum(r["verdict"] == "move_on" for r in gap), len(gap),
            sum(r["verdict"] != "move_on" for r in ok), len(ok)))
        for r in mine:
            if (r["verdict"] == "move_on") != (want[r["case"]] == "move_on"):
                print("   %s key %s, judge %s: %s" % (r["case"], want[r["case"]], r["verdict"], r["missing"][:160].encode("ascii", "replace").decode()))


if __name__ == "__main__":
    S.load_env()
    cmd = sys.argv[2]
    if cmd == "score":
        score()
    else:
        {"criteria": criteria, "judge": judge}[cmd](anthropic.Anthropic())
