"""PROTOTYPE, throwaway. How does Suro stop a mastery criterion from asking for more than a correct answer gives?

The ticket of the same name has the agreements of 2026-12-04: one paid run, six variants, a ceiling of $8, and the
pass lines of 2026-12-03 unchanged. The run uses two new materials, so no question was in an earlier test.

The variants. Each one runs on Sonnet 5.5 at low effort and on Haiku 5.5 at high effort.

  v1  the judge prompt of step 2 of the judge test: the baseline
  v2  v1 plus the rule on the passage (QUOTE_RULE)
  v3  v1 plus the rule that the judge reads the question first (QUESTION_RULE)
  v4  v2 and v3 together
  v5  the baseline prompt, with a mastery criterion that a second call wrote under a stricter rule (STRICT_RULE)
  v6  v5 plus the rule on the passage

The order of the commands. `[paid]` commands check the ledger when they start. Run one paid command at a time.

  python critfix.py upload                      free: sends the two PDF files to the Files API
  python critfix.py count                       free: the tokens of each material
  python critfix.py split --material NAME       [paid] the split, in the form that ADR 0004 records
  python critfix.py rewrite                     [paid, small] the criteria of v5 and v6
  python critfix.py answers --material NAME     [paid] the test answers
  python critfix.py onepart                     [paid, small] the answers to one part of a question
  python critfix.py estimate                    free: the size and the cost of step 1
  python critfix.py submit                      [paid with --go] step 1 as one batch
  python critfix.py collect
  python critfix.py report
  python critfix.py estimate2 --variants v1,v4  free: the size and the cost of step 2
  python critfix.py submit2 --variants v1,v4    [paid with --go] 2 more runs on 60 answers, and the disputed answers
  python critfix.py collect2
  python critfix.py report

The 2 more runs of the variant that the owner picked, v4, ran later as their own batch:

  python critfix.py submit2 --variants v4 --tag 3 --no-arbiter      [paid with --go]
  python critfix.py collect2 --tag 3

No call has a fallback model. A reply from another model would not be a result for the model under test.
"""
import argparse
import base64
import json
import random
import re
import sys

import anthropic

import split as S
import perq as P
import judgemodel as J
import judgestep2 as J2

OUT = S.HERE / "results" / "critfix"
OUT.mkdir(parents=True, exist_ok=True)
S.LEDGER = OUT / "ledger.jsonl"
MAX_USD = 8.00                       # the owner's ceiling of 2026-12-04 for this ticket
MATERIALS = {"psych-memory": "materials/psych-memory.pdf", "black-death": "materials/black-death.pdf"}
S.MATERIALS.update(MATERIALS)        # judgestep2 reads the pages through this table
SPLIT_MODEL, SPLIT_EFFORT = "claude-sonnet-5-5", "high"
WRITER, WRITER_EFFORT = "claude-opus-5-5", "medium"      # not a judge under test
SETTINGS = [("claude-sonnet-5-5", "low"), ("claude-haiku-5-5", "high")]
KINDS = ["full", "core", "flawed", "side_error", "repeat", "one_part"]
N_RUNS_SAMPLE = 60
MAX_DISPUTED = 35                    # the agreement allows at most 40. 35 keeps step 2 under the ceiling.

# --- The wording under test -------------------------------------------------------------------------------------

# v2, v4, v6. The first two sentences are the reviewer's, with "passage" for "quote", which is the prompt's word.
QUOTE_RULE = """
Use the passage only to check whether a statement in the answer is wrong. Never require a detail from the passage that the mastery criterion does not state. The passage is a short extract of the material. A statement that the passage does not mention is not wrong for that reason.
"""

# v3, v4. It follows the first two paragraphs of the judge prompt.
QUESTION_RULE = """
Read the question before the mastery criterion. The learner sees the question and never sees the mastery criterion. Require a part of the mastery criterion only if a correct answer to the question, as asked, must state it. Do not require any of these:
- a fact that the question itself states;
- a contrast with a wrong idea that the question does not ask about;
- the reverse case of a relationship, when the question does not ask for both cases;
- a word such as "only" or "whole" that the answer implies.
"""

# v5, v6. In Suro, this text would follow the instruction for mastery_criterion in the split prompt.
STRICT_RULE = """Every part of the criterion must be something that the short answer states and that the question asks for. A learner who answers the question correctly in one or two short sentences must meet every part. So do not put any of these in the criterion:
- a fact that the question itself states;
- a contrast with a wrong idea, such as "not because ...", unless the question asks for the contrast;
- the reverse case of a relationship, unless the question asks for both cases;
- a word such as "only", "always", or "whole", unless an answer is wrong without it;
- a step or a detail of method that the question does not ask for."""

CRITERION_RULE = """from that short answer, take the one claim that an answer to this question must show to prove the core idea of the concept. Write it as one sentence. An answer either shows it or does not. Leave out examples, secondary points, and details. Do not use degree words such as "fully", "partly", "clearly", or "in detail". The judge treats every part of the criterion as a requirement, and it uses the criterion for this question only."""
assert CRITERION_RULE in P.SYSTEM     # the same words as the split prompt

REWRITE_SYSTEM = """You prepare a study material for a tutor of adult learners. A quiz asks each question in the list, word for word, and a judge checks each learner answer against the mastery criterion of that one question.

For each question you get the name of the concept, the passage of the material that states the concept, the question, and a correct short answer.

- mastery_criterion: %s
  %s""" % (CRITERION_RULE, STRICT_RULE.replace("\n", "\n  "))

REWRITE_SCHEMA = {
    "type": "object",
    "properties": {"criteria": {"type": "array", "items": {
        "type": "object",
        "properties": {"id": {"type": "string"}, "mastery_criterion": {"type": "string"}},
        "required": ["id", "mastery_criterion"], "additionalProperties": False}}},
    "required": ["criteria"], "additionalProperties": False,
}

OLD_HEAD = "The mastery criterion states what an answer must show. It is the authority on what is enough."
NEW_HEAD = "The mastery criterion states the core idea that an answer must show."
assert OLD_HEAD in J.HEAD
HEAD_Q = J.HEAD.replace(OLD_HEAD, NEW_HEAD) + QUESTION_RULE
OLD_1, NEW_1 = "shows everything the mastery criterion states", "shows every required part of the mastery criterion"
OLD_2, NEW_2 = "a part of what the mastery criterion states is missing or vague", "a required part of the mastery criterion is missing or vague"
assert OLD_1 in J.THREE and OLD_2 in J.THREE
THREE_Q = J.THREE.replace(OLD_1, NEW_1).replace(OLD_2, NEW_2)

# variant: (the head, the passage text, the verdict text, which criterion)
VARIANTS = {
    "v1": (J.HEAD, J2.PASSAGE_N, J.THREE, "split"),
    "v2": (J.HEAD, J2.PASSAGE_N + QUOTE_RULE, J.THREE, "split"),
    "v3": (HEAD_Q, J2.PASSAGE_N, THREE_Q, "split"),
    "v4": (HEAD_Q, J2.PASSAGE_N + QUOTE_RULE, THREE_Q, "split"),
    "v5": (J.HEAD, J2.PASSAGE_N, J.THREE, "strict"),
    "v6": (J.HEAD, J2.PASSAGE_N + QUOTE_RULE, J.THREE, "strict"),
}


def system(variant):
    head, passage, three, _ = VARIANTS[variant]
    return head + passage + J.REASON + three


# --- The questions and the answers ------------------------------------------------------------------------------

def split_path(material):
    return OUT / ("split_%s.json" % material)


def questions(material, per_material=None):
    """Every quiz question of the split, with its own criterion. --per-material cuts the concepts, by the seed."""
    concepts = S.concepts_of(S.read_json(split_path(material)))
    if per_material and len(concepts) > per_material:
        keep = set(c["id"] for c in random.Random(S.SEED).sample(concepts, per_material))
        concepts = [c for c in concepts if c["id"] in keep]
    out = []
    for c in concepts:
        for i, q in enumerate(c["questions"]):
            out.append(dict(q, id="%s.q%d" % (c["id"], i + 1), concept=c["id"], name=c["name"], ckind=c["kind"],
                            quote=c["quote"], pages=c["pages"]))
    return out


def answers(per_material=None):
    """One entry for each answer: the question, both criteria, the quote, and the answer text."""
    out = []
    for material in MATERIALS:
        written = {a["id"]: a for a in S.read_json(OUT / ("answers_%s.json" % material))["answers"]}
        strict = {c["id"]: c["mastery_criterion"] for c in S.read_json(OUT / ("rewrite_%s.json" % material))["criteria"]}
        part_file = OUT / ("onepart_%s.json" % material)
        parts = {a["id"]: a for a in S.read_json(part_file)["answers"]} if part_file.exists() else {}
        for q in questions(material, per_material):
            texts = dict(written[q["id"]], repeat=q["quote"])
            if parts.get(q["id"], {}).get("parts", 1) > 1 and parts[q["id"]]["one_part"].strip():
                texts["one_part"] = parts[q["id"]]["one_part"]
            for kind in KINDS:
                if kind in texts:
                    out.append({"material": material, "qid": q["id"], "concept": q["concept"], "ckind": q["ckind"],
                                "qtype": q["type"], "kind": kind, "name": q["name"], "question": q["question"],
                                "split": q["mastery_criterion"], "strict": strict[q["id"]], "quote": q["quote"],
                                "pages": q["pages"], "answer": texts[kind]})
    return out


def user_text(a, which):
    return ("Concept: %s\n\n<passage>\n%s\n</passage>\n\nThe tutor asked: %s\n\n<criterion>\n%s\n</criterion>\n\n"
            "The learner answered:\n<answer>\n%s\n</answer>" % (a["name"], a["quote"], a["question"], a[which], a["answer"]))


def judge_params(variant, model, effort, a):
    return {"model": model, "max_tokens": 16000, "system": system(variant),
            "messages": [{"role": "user", "content": user_text(a, VARIANTS[variant][3])}],
            "output_config": {"effort": effort, "format": {"type": "json_schema", "schema": J.schema(3)}}}


def row_of(variant, model, effort, run, a):
    return {"arm": variant, "model": model, "effort": effort, "run": run, "material": a["material"], "qid": a["qid"],
            "kind": a["kind"], "ckind": a["ckind"], "qtype": a["qtype"]}


# --- The free commands and the small paid commands --------------------------------------------------------------

def cmd_upload(client, args):
    path = OUT / "files.json"
    ids = S.read_json(path) if path.exists() else {}
    for name, rel in MATERIALS.items():
        if name not in ids:
            ids[name] = client.files.upload(file=(name + ".pdf", (S.HERE / rel).read_bytes(), "application/pdf")).id
            print("[OK] uploaded", name)
    S.write_json(path, ids)


def cmd_count(client, args):
    for name, rel in MATERIALS.items():
        # The token counter refuses a file from the Files API, so the count sends the PDF itself.
        doc = {"type": "document", "source": {"type": "base64", "media_type": "application/pdf",
                                              "data": base64.standard_b64encode((S.HERE / rel).read_bytes()).decode("ascii")}}
        for model, out_guess, label in ((SPLIT_MODEL, 30000, "the split"), (WRITER, 16000, "the answers")):
            p = S.PRICES[model]
            n = client.messages.count_tokens(
                model=model, system=S.COMMON_SYSTEM,
                messages=[{"role": "user", "content": [doc, {"type": "text", "text": P.SYSTEM % ""}]}]).input_tokens
            print("%-13s %-18s %7d tokens, %s is about $%.2f" % (
                name, model, n, label, (n * p["in"] * 1.25 + out_guess * p["out"]) / 1e6))
    print("The ledger is at $%.2f, and the limit is $%.2f." % (S.spent(), MAX_USD))


def cmd_split(client, args):
    S.check_budget(MAX_USD)
    out = split_path(args.material)
    if out.exists():
        sys.exit("[skip] %s exists." % out.name)
    ids = S.read_json(OUT / "files.json")
    content = [S.doc_block(ids[args.material]), {"type": "text", "text": "Split this material."}]
    data = P.big_call(client, "split", SPLIT_MODEL, SPLIT_EFFORT, P.SYSTEM % "", content, P.SCHEMA, {"material": args.material})
    if data:
        S.write_json(out, data)
        qs = questions(args.material)
        print("[OK] %d concepts, %d questions" % (len({q["concept"] for q in qs}), len(qs)))


def cmd_rewrite(client, args):
    S.check_budget(MAX_USD)
    for material in MATERIALS:
        out = OUT / ("rewrite_%s.json" % material)
        if out.exists():
            print("[skip] %s exists." % out.name)
            continue
        # The call gets no material and no criterion of the split.
        listing = [{"id": q["id"], "name": q["name"], "passage": q["quote"], "question": q["question"],
                    "short_answer": q["short_answer"]} for q in questions(material)]
        content = [{"type": "text", "text": "The questions:\n" + json.dumps(listing, indent=1)}]
        data = P.big_call(client, "rewrite", SPLIT_MODEL, SPLIT_EFFORT, REWRITE_SYSTEM, content, REWRITE_SCHEMA,
                          {"material": material}, 32000)
        if data:
            missing = {q["id"] for q in questions(material)} - {c["id"] for c in data["criteria"]}
            if missing:
                sys.exit("[ERROR] no criterion for %s" % sorted(missing))
            S.write_json(out, data)


def cmd_answers(client, args):
    S.check_budget(MAX_USD)
    out = OUT / ("answers_%s.json" % args.material)
    if out.exists():
        sys.exit("[skip] %s exists." % out.name)
    ids = S.read_json(OUT / "files.json")
    # The writer sees the question only. It never sees a mastery criterion or a short answer.
    listing = [{"id": q["id"], "name": q["name"], "question": q["question"]} for q in questions(args.material)]
    content = [S.doc_block(ids[args.material]), {"type": "text", "text": "The concepts:\n" + json.dumps(listing, indent=1)}]
    data = P.big_call(client, "answers", WRITER, WRITER_EFFORT, P.ANSWERS_SYSTEM, content, P.ANSWERS_SCHEMA,
                      {"material": args.material})
    if data:
        missing = {q["id"] for q in questions(args.material)} - {a["id"] for a in data["answers"]}
        if missing:
            sys.exit("[ERROR] no answers for %s" % sorted(missing))
        S.write_json(out, data)


def cmd_onepart(client, args):
    S.check_budget(MAX_USD)
    for material in MATERIALS:
        out = OUT / ("onepart_%s.json" % material)
        if out.exists():
            print("[skip] %s exists." % out.name)
            continue
        listing = [{"id": q["id"], "question": q["question"], "short_answer": q["short_answer"]} for q in questions(material)]
        content = [{"type": "text", "text": "The questions:\n" + json.dumps(listing, indent=1)}]
        data = P.big_call(client, "onepart", WRITER, WRITER_EFFORT, J.ONEPART_SYSTEM, content, J.ONEPART_SCHEMA,
                          {"material": material}, 32000)
        if data:
            S.write_json(out, data)


# --- Step 1: every variant, one run -----------------------------------------------------------------------------

def estimate(model, params):
    """USD for one request in a batch: about 4 characters for each input token, and the output of the judge test."""
    p = S.PRICES[model]
    system_text = params["system"]
    tokens_in = (len(system_text) + len(params["messages"][0]["content"])) / 4 + 150
    tokens_out = {"claude-sonnet-5-5": 90, "claude-haiku-5-5": 450, J2.ARBITER: 900}[model]
    return (tokens_in * p["in"] + tokens_out * p["out"]) / 1e6 / 2


def step1(per_material):
    out = []
    for variant in VARIANTS:
        for model, effort in SETTINGS:
            for a in answers(per_material):
                out.append((row_of(variant, model, effort, 1, a), judge_params(variant, model, effort, a)))
    return out


def print_estimate(reqs, label):
    total = 0.0
    for key in sorted({(r["arm"], r["model"]) for r, _ in reqs}):
        mine = [(r, p) for r, p in reqs if (r["arm"], r["model"]) == key]
        usd = sum(estimate(r["model"], p) for r, p in mine)
        total += usd
        print("%-8s %-18s %5d requests, about $%.2f" % (key[0], key[1], len(mine), usd))
    print("%s: %d requests, about $%.2f as a batch, $%.2f with a 15%% margin." % (label, len(reqs), total, total * 1.15))
    print("The ledger is at $%.2f, and the limit is $%.2f." % (S.spent(), MAX_USD))
    return total


def cmd_estimate(client, args):
    kinds = {}
    all_answers = answers(args.per_material)
    for a in all_answers:
        kinds[a["kind"]] = kinds.get(a["kind"], 0) + 1
    print("questions: %d, answers: %s" % (len({(a["material"], a["qid"]) for a in all_answers}), kinds))
    print("fact concepts: %d questions" % len({(a["material"], a["qid"]) for a in all_answers if a["ckind"] == "fact_or_definition"}))
    reqs = step1(args.per_material)
    return reqs, print_estimate(reqs, "step 1")


def send(client, args, reqs, total, bfile):
    if bfile.exists():
        sys.exit("[skip] %s exists." % bfile.name)
    if S.spent() + total * 1.15 > MAX_USD:
        sys.exit("[ERROR] the estimate with a 15% margin passes the limit. Nothing was sent.")
    if not args.go:
        sys.exit("Nothing was sent. Add --go to send the batch.")
    index, batch_requests = {}, []
    for row, params in reqs:
        cid = "c%05d" % len(batch_requests)
        index[cid] = row
        batch_requests.append({"custom_id": cid, "params": params})
    batch = client.messages.batches.create(requests=batch_requests)
    S.write_json(bfile, {"id": batch.id, "index": index, "per_material": args.per_material})
    print("[OK] sent batch", batch.id)


def fetch(client, bfile, jfile, step):
    info = S.read_json(bfile)
    batch = client.messages.batches.retrieve(info["id"])
    print("status:", batch.processing_status, batch.request_counts)
    if batch.processing_status != "ended" or info.get("collected"):
        return
    with open(jfile, "a", encoding="utf-8") as f:
        for entry in client.messages.batches.results(info["id"]):
            row = dict(info["index"][entry.custom_id])
            if entry.result.type == "succeeded":
                msg = entry.result.message
                cost = S.record(step, row["model"], msg.usage, {"effort": row["effort"], "arm": row["arm"]}, factor=0.5)
                row.update(usd=cost["usd"], stop_reason=msg.stop_reason)
                if msg.stop_reason == "end_turn":
                    row.update(json.loads(next(b.text for b in msg.content if b.type == "text")))
            else:
                row["error"] = entry.result.type
            f.write(json.dumps(row) + "\n")
    info["collected"] = True
    S.write_json(bfile, info)
    print("[OK] collected. The ledger is at about $%.2f" % S.spent())


def cmd_submit(client, args):
    reqs, total = cmd_estimate(client, args)
    send(client, args, reqs, total, OUT / "batch1.json")


def cmd_collect(client, args):
    fetch(client, OUT / "batch1.json", OUT / "judge1.jsonl", "judge-batch")


# --- Step 2: two more runs for the consistency line, and the disputed answers -----------------------------------

def read_rows(name):
    path = OUT / name
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def disputed(rows):
    """Answers on which the Sonnet 5.5 settings of step 1 do not agree on Move on. At most MAX_DISPUTED, by the seed."""
    votes = {}
    for r in rows:
        if r["model"] == SETTINGS[0][0] and r["run"] == 1 and "verdict" in r:
            votes.setdefault((r["material"], r["qid"], r["kind"]), []).append(r["verdict"] == "move_on")
    keys = sorted(k for k, v in votes.items() if 0 < sum(v) < len(v))
    disputed.total = len(keys)
    if len(keys) > MAX_DISPUTED:
        keys = sorted(random.Random(S.SEED).sample(keys, MAX_DISPUTED))
    return keys


def step2(variants, per_material, with_arbiter=True):
    all_answers = answers(per_material)
    sample = random.Random(S.SEED).sample(range(len(all_answers)), min(N_RUNS_SAMPLE, len(all_answers)))
    out = []
    for variant in variants:
        for model, effort in SETTINGS:
            for run in (2, 3):
                for i in sample:
                    a = all_answers[i]
                    out.append((row_of(variant, model, effort, run, a), judge_params(variant, model, effort, a)))
    if not with_arbiter:
        return out
    keys = set(disputed(read_rows("judge1.jsonl")))
    for a in all_answers:
        if (a["material"], a["qid"], a["kind"]) in keys:
            row = row_of("arbiter", J2.ARBITER, "medium", 1, a)
            pages = J2.pages_text(a["material"], tuple(a["pages"]))
            out.append((row, {
                "model": J2.ARBITER, "max_tokens": 16000, "system": J2.ARBITER_SYSTEM,
                "messages": [{"role": "user", "content": "<pages>\n%s\n</pages>\n\nThe tutor asked: %s\n\nThe learner answered:\n<answer>\n%s\n</answer>" % (
                    pages, a["question"], a["answer"])}],
                "output_config": {"effort": "medium", "format": {"type": "json_schema", "schema": J2.ARBITER_SCHEMA}}}))
    return out


def cmd_estimate2(client, args):
    info = S.read_json(OUT / "batch1.json")
    variants = [v for v in args.variants.split(",") if v]
    assert variants and all(v in VARIANTS for v in variants), "name the variants, for example --variants v1,v4"
    reqs = step2(variants, info.get("per_material"), not args.no_arbiter)
    return reqs, print_estimate(reqs, "step 2")


def cmd_submit2(client, args):
    reqs, total = cmd_estimate2(client, args)
    args.per_material = S.read_json(OUT / "batch1.json").get("per_material")
    send(client, args, reqs, total, OUT / ("batch%s.json" % args.tag))


def cmd_collect2(client, args):
    fetch(client, OUT / ("batch%s.json" % args.tag), OUT / ("judge%s.jsonl" % args.tag), "step2-batch")


# --- The report -------------------------------------------------------------------------------------------------

# The pass lines of 2026-12-03, as the share of verdicts that may be wrong.
HOLD = {"flawed": 0.02, "side_error": 0.10, "repeat": 0.10, "one_part": 0.10}    # Move on is the error
LET = {"full": 0.02, "core": 0.10}                                               # no Move on is the error
UNSUPPORTED = re.compile(r"unsupported|not support|cannot confirm|can't confirm|does not (show|mention|state|say)|"
                         r"not (shown|mentioned|stated|given) in the passage|never gave", re.I)


def cmd_report(client, args):
    rows = read_rows("judge1.jsonl") + read_rows("judge2.jsonl") + read_rows("judge3.jsonl")
    arbiter = {(r["material"], r["qid"], r["kind"]): r for r in rows if r["arm"] == "arbiter" and "correct" in r}
    bad = [r for r in rows if r["arm"] != "arbiter" and "verdict" not in r]
    rows = [r for r in rows if r["arm"] != "arbiter" and "verdict" in r]
    L = ["# A mastery criterion that asks for too much: results", "",
         "%d verdicts, and %d requests without a verdict. The ledger is at $%.2f." % (len(rows), len(bad), S.spent()), "",
         "Each cell is wrong verdicts / answers, on run 1. Hold-back columns count a Move on. "
         "Let-through columns count a verdict that is not Move on. `*` marks a cell over its pass line. "
         "\"flawed, fact\" must be 0. \"same\" is the answers with one verdict on 3 runs, of the 60 sampled. "
         "\"form\" is the reasons of the verdicts without Move on that start with \"Your answer\" and have at most 60 words. "
         "\"denied\" is full plus core, the figure that the 3-answer rule compares.", "",
         "| variant | model | flawed | flawed, fact | side error | repeat | one part | full | core | denied | same | form | lines failed | $ per verdict |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for model, effort in SETTINGS:
        for variant in VARIANTS:
            mine = [r for r in rows if (r["arm"], r["model"]) == (variant, model)]
            if not mine:
                continue
            one = [r for r in mine if r["run"] == 1]
            cells, failed = [], 0

            def cell(sub, error_is_move_on, line):
                wrong = sum(1 for r in sub if (r["verdict"] == "move_on") == error_is_move_on)
                over = bool(sub) and wrong / len(sub) > line
                return "%d/%d%s" % (wrong, len(sub), "*" if over else ""), over

            c, o = cell([r for r in one if r["kind"] == "flawed"], True, HOLD["flawed"]); cells.append(c); failed += o
            c, o = cell([r for r in one if r["kind"] == "flawed" and r["ckind"] == "fact_or_definition"], True, 0.0)
            cells.append(c); failed += o
            for kind in ("side_error", "repeat", "one_part"):
                c, o = cell([r for r in one if r["kind"] == kind], True, HOLD[kind]); cells.append(c); failed += o
            for kind in ("full", "core"):
                c, o = cell([r for r in one if r["kind"] == kind], False, LET[kind]); cells.append(c); failed += o
            cells.append(str(sum(1 for r in one if r["kind"] in LET and r["verdict"] != "move_on")))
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
            L.append("| %s | %s %s | %s | %d | %.4f |" % (variant, model.replace("claude-", ""), effort, " | ".join(cells), failed,
                                                       sum(r["usd"] for r in mine) / len(mine)))

    # The wrong denials, by cause. The split by cause is a word match on the reason. A person or a model must read them.
    L += ["", "## The denied full and core answers, by a word match on the reason", "",
          "\"unsupported\" is a reason that calls a detail unsupported or not shown. \"missing part\" is every other reason.", "",
          "| variant | model | unsupported | missing part |", "|---|---|---|---|"]
    detail = []
    key_answers = {(a["material"], a["qid"], a["kind"]): a for a in answers(S.read_json(OUT / "batch1.json").get("per_material"))}
    for model, effort in SETTINGS:
        for variant in VARIANTS:
            den = [r for r in rows if (r["arm"], r["model"], r["run"]) == (variant, model, 1)
                   and r["kind"] in LET and r["verdict"] != "move_on"]
            if not [r for r in rows if (r["arm"], r["model"]) == (variant, model)]:
                continue
            uns = [r for r in den if UNSUPPORTED.search(r["reason"])]
            L.append("| %s | %s | %d | %d |" % (variant, model.replace("claude-", ""), len(uns), len(den) - len(uns)))
            for r in den:
                a = key_answers[(r["material"], r["qid"], r["kind"])]
                arb = arbiter.get((r["material"], r["qid"], r["kind"]))
                detail += ["### %s, %s: %s %s, %s, %s" % (variant, model.replace("claude-", ""), r["material"], r["qid"], r["kind"], r["verdict"]),
                           "- Question: %s" % a["question"], "- Criterion: %s" % a[VARIANTS[variant][3]],
                           "- Answer: %s" % a["answer"], "- Reason: %s" % r["reason"],
                           "- Fable 5.2: %s" % ("correct %s, answers the question %s. %s" % (arb["correct"], arb["answers_question"], arb["note"]) if arb else "not read"), ""]
    keys = disputed(rows)
    L += ["", "## Disputed answers", "",
          "The Sonnet 5.5 settings of step 1 do not agree on Move on for %d answers (at most %d are read). Fable 5.2 read %d. "
          "It got the pages of the concept, and not the whole material." % (disputed.total, MAX_DISPUTED, len(arbiter))]
    for kind in KINDS:
        read = [v for k, v in arbiter.items() if k[2] == kind]
        if read:
            ok = sum(1 for v in read if v["correct"] and v["answers_question"] and v["own_words"])
            L.append("- %s: %d read, %d correct, complete, and in the learner's own words." % (kind, len(read), ok))
    (OUT / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (OUT / "denials.md").write_text("# Every denied full or core answer of run 1\n\n" + "\n".join(detail) + "\n", encoding="utf-8")
    print("\n".join(L))


def main():
    ap = argparse.ArgumentParser()
    cmds = {"upload": cmd_upload, "count": cmd_count, "split": cmd_split, "rewrite": cmd_rewrite, "answers": cmd_answers,
            "onepart": cmd_onepart, "estimate": cmd_estimate, "submit": cmd_submit, "collect": cmd_collect,
            "estimate2": cmd_estimate2, "submit2": cmd_submit2, "collect2": cmd_collect2, "report": cmd_report}
    ap.add_argument("cmd", choices=list(cmds))
    ap.add_argument("--material", choices=list(MATERIALS))
    ap.add_argument("--per-material", type=int, default=None, help="use at most this many concepts of each material")
    ap.add_argument("--variants", default="")
    ap.add_argument("--tag", default="2", help="the number in the names of the batch file and the verdict file of step 2")
    ap.add_argument("--no-arbiter", action="store_true", help="step 2 without the reading of the disputed answers")
    ap.add_argument("--go", action="store_true")
    args = ap.parse_args()
    client = None
    if args.cmd not in ("estimate", "estimate2", "report"):
        S.load_env()
        client = anthropic.Anthropic()
    cmds[args.cmd](client, args)


if __name__ == "__main__":
    main()
