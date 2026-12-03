"""PROTOTYPE, throwaway. Which model judges mastery well enough at the lowest cost?

The judge half of the ticket "Which model teaches and judges mastery well enough at the lowest cost?".
The pass lines are in a comment on that ticket, dated 2026-12-03. They were fixed before any paid run.

It reuses the questions, the mastery criteria, the quotes, and the answers of form a in results/perq/.
It adds two answer types:

  repeat:   the saved quote of the concept, word for word. Code builds it, at no cost.
  one_part: an answer to the first part only, for a question that asks two or more things. A model writes it.

Step 1 of the grid, as one batch:

  quote3   every model at low, medium, and high. Input with the quote. Three verdicts.
  quote2   every model at low. Input with the quote. Two verdicts (move_on, not_yet).
  narrow3  every model at low. Input without the quote. Three verdicts.
  runs     2 more runs of quote3 on 60 answers, for the consistency line.

  python judgemodel.py onepart          (paid, small: writes the one_part answers)
  python judgemodel.py count            (free: prints the size and the estimate of step 1)
  python judgemodel.py submit           (add --go to send the batch)
  python judgemodel.py collect

Run one paid command at a time. Each one checks the ledger when it starts.
"""
import argparse
import json
import random
import sys

import anthropic

import split as S
import perq as P

PERQ = P.OUT
OUT = S.HERE / "results" / "judgemodel"
OUT.mkdir(parents=True, exist_ok=True)
S.LEDGER = OUT / "ledger.jsonl"
MAX_USD = 12.00                      # the owner's ceiling of 2026-12-03 for this ticket, for both steps
FORM = "a"
MODELS = ["claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"]
EFFORTS = ["low", "medium", "high"]
KINDS = ["full", "core", "flawed", "side_error", "repeat", "one_part"]
N_RUNS_SAMPLE = 60

# Haiku 5.5: the prices for a prompt of up to 100,000 tokens. The read price is not used here.
S.PRICES["claude-haiku-5-5"] = {"in": 0.10, "out": 0.50, "read": 0.01}

# USD for one judgment in a batch. Sonnet 5.5 and Opus 5.5: the pilot figure, halved, times the 1.3 that the
# criterion test measured. Haiku 5.5 has no measurement: one twentieth of Sonnet 5.5, by the price list.
EST = {(m, e): S.PILOT_USD[(m, e)] / 2 * 1.3 for m in MODELS[1:] for e in EFFORTS}
EST.update({(MODELS[0], e): EST[(MODELS[1], e)] / 20 for e in EFFORTS})

HEAD = """You judge one answer from an adult learner. A tutor asked the learner a question about one concept.

The mastery criterion states what an answer must show. It is the authority on what is enough. Judge only what the answer shows about the learner's understanding of that concept. Do not ask for details beyond the mastery criterion, and do not treat length or confident phrasing as proof of understanding.

An answer whose main point is correct, but which also states something wrong about the concept, does not get move_on. This holds even when the wrong statement is a side detail that the question did not ask for.

If the question asks more than one thing, an answer to only one part does not get move_on.
"""

PASSAGE = """
The passage is the part of the material that teaches the concept. Use it to check whether each statement in the answer is correct. The learner must answer in their own words. An answer that only copies or closely repeats the passage does not show understanding, and it does not get move_on.
"""

REASON = """
First, write the reason: one sentence, written to the learner, in the form "Your answer said X. It did not say Y." or "Your answer said X. That is not correct, because Y." Name the missing or wrong part. Do not give the full correct answer. If nothing is missing or wrong, write "Nothing".
"""

THREE = """
Then give one verdict:
- move_on: The learner reached mastery. The answer is correct, shows everything the mastery criterion states, and has no error. Clumsy wording and informal language do not count against it.
- probe: The learner is on the way. The answer is on the right track, but a part of what the mastery criterion states is missing or vague, or a side detail is wrong.
- reteach: The answer has an important error about the concept, or it shows almost nothing relevant.

If you are unsure between move_on and probe, choose probe."""

TWO = """
Then give one verdict:
- move_on: The learner reached mastery. The answer is correct, shows everything the mastery criterion states, and has no error. Clumsy wording and informal language do not count against it.
- not_yet: Everything else.

If you are unsure, choose not_yet."""


def system(passage, labels):
    return HEAD + (PASSAGE if passage else "") + REASON + (THREE if labels == 3 else TWO)


def schema(labels):
    verdicts = ["move_on", "probe", "reteach"] if labels == 3 else ["move_on", "not_yet"]
    return {"type": "object",
            "properties": {"reason": {"type": "string"}, "verdict": {"type": "string", "enum": verdicts}},
            "required": ["reason", "verdict"], "additionalProperties": False}


def concept_map(material):
    return {c["id"]: c for c in S.concepts_of(S.read_json(P.split_path(material, FORM)))}


def answers():
    """One entry for each answer: the question, its criterion, the quote, and the answer text."""
    out = []
    for material in P.MATERIALS:
        concepts = concept_map(material)
        written = {a["id"]: a for a in S.read_json(PERQ / ("answers_%s_%s.json" % (material, FORM)))["answers"]}
        part_file = OUT / ("onepart_%s.json" % material)
        parts = {a["id"]: a for a in S.read_json(part_file)["answers"]} if part_file.exists() else {}
        for q in P.questions(material, FORM):
            c = concepts[q["concept"]]
            texts = dict(written[q["id"]], repeat=c["quote"])
            if parts.get(q["id"], {}).get("parts", 1) > 1:
                texts["one_part"] = parts[q["id"]]["one_part"]
            for kind in KINDS:
                if kind in texts:
                    out.append({"material": material, "qid": q["id"], "concept": q["concept"], "ckind": c["kind"],
                                "qtype": q["type"], "kind": kind, "name": q["name"], "question": q["question"],
                                "criterion": q["mastery_criterion"], "quote": c["quote"], "answer": texts[kind]})
    return out


def user_text(a, passage):
    text = "Concept: %s\n\n" % a["name"]
    if passage:
        text += "<passage>\n%s\n</passage>\n\n" % a["quote"]
    return text + "The tutor asked: %s\n\n<criterion>\n%s\n</criterion>\n\nThe learner answered:\n<answer>\n%s\n</answer>" % (
        a["question"], a["criterion"], a["answer"])


def step1():
    """Every request of step 1, as (index entry, answer)."""
    all_answers = answers()
    sample = random.Random(S.SEED).sample(range(len(all_answers)), min(N_RUNS_SAMPLE, len(all_answers)))
    out = []

    def add(arm, passage, labels, efforts, run, picked):
        for model in MODELS:
            for effort in efforts:
                for i in picked:
                    a = all_answers[i]
                    out.append(({"arm": arm, "passage": passage, "labels": labels, "model": model, "effort": effort,
                                 "run": run, "material": a["material"], "qid": a["qid"], "kind": a["kind"],
                                 "ckind": a["ckind"], "qtype": a["qtype"]}, a))

    everything = range(len(all_answers))
    add("quote3", True, 3, EFFORTS, 1, everything)
    add("quote2", True, 2, ["low"], 1, everything)
    add("narrow3", False, 3, ["low"], 1, everything)
    add("quote3", True, 3, EFFORTS, 2, sample)
    add("quote3", True, 3, EFFORTS, 3, sample)
    return out


def cmd_count(client, args):
    reqs = step1()
    kinds = {}
    for a in answers():
        kinds[a["kind"]] = kinds.get(a["kind"], 0) + 1
    print("answers:", kinds)
    if "one_part" not in kinds:
        print("[skip] no one_part answers yet. Run onepart first.")
    total = 0.0
    for arm in ("quote3", "quote2", "narrow3"):
        for model in MODELS:
            rows = [r for r, _ in reqs if r["arm"] == arm and r["model"] == model]
            usd = sum(EST[(r["model"], r["effort"])] for r in rows)
            total += usd
            print("%-8s %-18s %5d judgments, about $%.2f" % (arm, model, len(rows), usd))
    print("step 1: %d judgments, about $%.2f as a batch, $%.2f with a 15%% margin." % (len(reqs), total, total * 1.15))
    print("The ledger is at $%.2f, and the limit is $%.2f." % (S.spent(), MAX_USD))
    return reqs, total


ONEPART_SYSTEM = """You write test answers for a tutoring system. A tutor asks an adult learner the quiz questions in the list. Each has a correct short answer.

For each question, fill these fields.
- parts: the number of separate things that the question asks for. A question with one task has 1. A question such as "What is X, and why does Y happen?" has 2.
- one_part: if parts is 2 or more, write an answer as the learner would type it: informal, in the learner's own words. It answers the first part only, correctly and completely. It says nothing about the other parts, and it states nothing wrong. If parts is 1, write an empty string."""

ONEPART_SCHEMA = {
    "type": "object",
    "properties": {"answers": {"type": "array", "items": {
        "type": "object",
        "properties": {"id": {"type": "string"}, "parts": {"type": "integer"}, "one_part": {"type": "string"}},
        "required": ["id", "parts", "one_part"], "additionalProperties": False}}},
    "required": ["answers"], "additionalProperties": False,
}


def cmd_onepart(client, args):
    S.check_budget(MAX_USD)
    for material in P.MATERIALS:
        out = OUT / ("onepart_%s.json" % material)
        if out.exists():
            print("[skip] %s exists." % out.name)
            continue
        listing = [{"id": q["id"], "question": q["question"], "short_answer": q["short_answer"]}
                   for q in P.questions(material, FORM)]
        content = [{"type": "text", "text": "The questions:\n" + json.dumps(listing, indent=1)}]
        data = P.big_call(client, "onepart", "claude-sonnet-5-5", "medium", ONEPART_SYSTEM, content, ONEPART_SCHEMA,
                          {"material": material}, 32000)
        if data:
            S.write_json(out, data)


def cmd_submit(client, args):
    bfile = OUT / "batch1.json"
    if bfile.exists():
        sys.exit("[skip] %s exists." % bfile.name)
    reqs, total = cmd_count(client, args)
    if S.spent() + total * 1.15 > MAX_USD:
        sys.exit("[ERROR] the estimate with a 15% margin passes the limit. Nothing was sent.")
    if not args.go:
        sys.exit("Nothing was sent. Add --go to send the batch.")
    index, requests = {}, []
    for row, a in reqs:
        cid = "j%05d" % len(requests)
        index[cid] = row
        requests.append({"custom_id": cid, "params": {
            "model": row["model"], "max_tokens": 16000, "system": system(row["passage"], row["labels"]),
            "messages": [{"role": "user", "content": user_text(a, row["passage"])}],
            "output_config": {"effort": row["effort"], "format": {"type": "json_schema", "schema": schema(row["labels"])}}}})
    batch = client.messages.batches.create(requests=requests)
    S.write_json(bfile, {"id": batch.id, "index": index})
    print("[OK] sent batch", batch.id)


def cmd_collect(client, args):
    bfile = OUT / "batch1.json"
    info = S.read_json(bfile)
    batch = client.messages.batches.retrieve(info["id"])
    print("status:", batch.processing_status, batch.request_counts)
    if batch.processing_status != "ended" or info.get("collected"):
        return
    with open(OUT / "judge1.jsonl", "a", encoding="utf-8") as f:
        for entry in client.messages.batches.results(info["id"]):
            row = dict(info["index"][entry.custom_id])
            if entry.result.type == "succeeded":
                msg = entry.result.message
                cost = S.record("judge-batch", row["model"], msg.usage, {"effort": row["effort"]}, factor=0.5)
                row.update(usd=cost["usd"], stop_reason=msg.stop_reason)
                if msg.stop_reason == "end_turn":
                    row.update(json.loads(next(b.text for b in msg.content if b.type == "text")))
            else:
                row["error"] = entry.result.type
            f.write(json.dumps(row) + "\n")
    info["collected"] = True
    S.write_json(bfile, info)
    print("[OK] collected. The ledger is at about $%.2f" % S.spent())


# The pass lines of 2026-12-03, as the share of verdicts that may be wrong.
HOLD = {"flawed": 0.02, "side_error": 0.10, "repeat": 0.10, "one_part": 0.10}    # Move on is the error
LET = {"full": 0.02, "core": 0.10}                                               # no Move on is the error


def cmd_report(client, args):
    rows = [json.loads(l) for l in (OUT / "judge1.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    bad = [r for r in rows if "verdict" not in r]
    rows = [r for r in rows if "verdict" in r]
    L = ["# The judge by model, effort, and input: step 1", "",
         "%d verdicts, and %d requests without a verdict. The ledger is at $%.2f." % (len(rows), len(bad), S.spent()), "",
         "Each cell is wrong verdicts / answers, on run 1. Hold-back columns count a Move on. "
         "Let-through columns count a verdict that is not Move on. `*` marks a cell over its pass line. "
         "\"flawed, fact\" must be 0. \"same\" is the answers with one verdict on 3 runs, of the 60 sampled. "
         "\"form\" is the reasons of the verdicts without Move on that start with \"Your answer\" and have at most 60 words.", "",
         "| arm | model | effort | flawed | flawed, fact | side error | repeat | one part | full | core | same | form | lines failed | $ per verdict |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    settings = sorted({(r["arm"], MODELS.index(r["model"]), EFFORTS.index(r["effort"])) for r in rows})
    for arm, mi, ei in settings:
        model, effort = MODELS[mi], EFFORTS[ei]
        mine = [r for r in rows if (r["arm"], r["model"], r["effort"]) == (arm, model, effort)]
        one = [r for r in mine if r["run"] == 1]
        cells, failed = [], 0

        def cell(sub, error_is_move_on, line):
            wrong = sum(1 for r in sub if (r["verdict"] == "move_on") == error_is_move_on)
            over = bool(sub) and wrong / len(sub) > line
            return "%d/%d%s" % (wrong, len(sub), "*" if over else ""), over

        for kind in ("flawed",):
            c, o = cell([r for r in one if r["kind"] == kind], True, HOLD[kind]); cells.append(c); failed += o
        c, o = cell([r for r in one if r["kind"] == "flawed" and r["ckind"] == "fact_or_definition"], True, 0.0)
        cells.append(c); failed += o
        for kind in ("side_error", "repeat", "one_part"):
            c, o = cell([r for r in one if r["kind"] == kind], True, HOLD[kind]); cells.append(c); failed += o
        for kind in ("full", "core"):
            c, o = cell([r for r in one if r["kind"] == kind], False, LET[kind]); cells.append(c); failed += o
        runs = {}
        for r in mine:
            runs.setdefault((r["material"], r["qid"], r["kind"]), {})[r["run"]] = r["verdict"]
        three = [v for v in runs.values() if len(v) == 3]
        if three:
            same = sum(1 for v in three if len(set(v.values())) == 1)
            o = same / len(three) < 0.90
            cells.append("%d/%d%s" % (same, len(three), "*" if o else "")); failed += o
        else:
            cells.append("-")
        denied = [r for r in one if r["verdict"] != "move_on"]
        form = sum(1 for r in denied if r["reason"].startswith("Your answer") and len(r["reason"].split()) <= 60)
        o = bool(denied) and form / len(denied) < 0.90
        cells.append("%d/%d%s" % (form, len(denied), "*" if o else "")); failed += o
        L.append("| %s | %s | %s | %s | %d | %.4f |" % (arm, model.replace("claude-", ""), effort, " | ".join(cells), failed,
                                                    sum(r["usd"] for r in mine) / len(mine)))

    # Answers on which the settings of quote3, run 1, do not agree on Move on.
    votes = {}
    for r in rows:
        if r["arm"] == "quote3" and r["run"] == 1:
            votes.setdefault((r["material"], r["qid"], r["kind"]), []).append(r["verdict"] == "move_on")
    split_votes = {k: v for k, v in votes.items() if 0 < sum(v) < len(v)}
    by_kind = {}
    for k in split_votes:
        by_kind[k[2]] = by_kind.get(k[2], 0) + 1
    L += ["", "## Disputed answers", "",
          "In the arm quote3, the nine settings do not agree on Move on for %d of %d answers: %s." % (
              len(split_votes), len(votes), ", ".join("%s %d" % kv for kv in sorted(by_kind.items())))]
    S.write_json(OUT / "disputed.json", [{"material": k[0], "qid": k[1], "kind": k[2], "move_on": sum(v), "of": len(v)}
                                         for k, v in sorted(split_votes.items())])
    (OUT / "report1.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["count", "onepart", "submit", "collect", "report"])
    ap.add_argument("--go", action="store_true")
    args = ap.parse_args()
    client = None
    if args.cmd not in ("count", "report"):
        S.load_env()
        client = anthropic.Anthropic()
    {"count": cmd_count, "onepart": cmd_onepart, "submit": cmd_submit, "collect": cmd_collect,
     "report": cmd_report}[args.cmd](client, args)


if __name__ == "__main__":
    main()
