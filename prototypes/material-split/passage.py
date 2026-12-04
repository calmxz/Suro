"""PROTOTYPE, throwaway. What does the judge do with a correct statement that it cannot check against its passage?

The ticket of the same name has the agreements of 2026-12-04: one paid run, five variants, a ceiling of $8, the
pass lines, and the rule for the winner. The run uses two new materials, so no question was in an earlier test.

The variants. Each one runs on Sonnet 5.5 at low effort.

  base    the adopted judge prompt (v4 of critfix.py), with the quote: the baseline
  pages   the same prompt, with the pages of the concept in place of the quote
  strong  the baseline with STRONG_RULE in place of the rule on the passage
  check   strong, and the judge lists each statement that the passage does not show (LIST_RULE). A second call
          checks the statements of each Move on against the whole material. A contradicted statement gives Probe.
  combo   the baseline prompt with the mastery criterion of the stricter rule (v4 with the criterion of v5)

The test answers. Opus 5.5 writes them. Six kinds are those of critfix.py. Four kinds are new: the core answer,
and then one more sentence with a known label.

  true_in    true, and the material states it outside the passage          Move on is right
  false_in   false, and the material contradicts it outside the passage    Move on is wrong
  false_out  false, and the material does not address it                   no pass line
  true_out   true, and the material does not address it                    no pass line

For true_in and false_in, the writer copies the sentence of the material that decides the label. Plain code looks
for that sentence in the pages. An answer whose sentence is not found, or is inside the passage, is not counted.

The order of the commands. `[paid]` commands check the ledger when they start. Run one paid command at a time.

  python passage.py upload                      free: sends the two PDF files to the Files API
  python passage.py count                       free: the tokens of each material
  python passage.py split --material NAME       [paid] the split, in the form that ADR 0004 records
  python passage.py rewrite                     [paid, small] the criteria of the combo variant
  python passage.py answers --material NAME     [paid] the six old kinds of test answers
  python passage.py onepart                     [paid, small] the answers to one part of a question
  python passage.py details --material NAME     [paid] the four new kinds
  python passage.py verify                      free: where each copied sentence is in the material
  python passage.py estimate                    free: the size and the cost of step 1
  python passage.py submit                      [paid with --go] step 1 as one batch
  python passage.py collect
  python passage.py check                       [paid with --go] the second call of the check variant
  python passage.py report
  python passage.py estimate2 --variants base,strong
  python passage.py submit2 --variants base,strong      [paid with --go] 2 more runs on 60 answers
  python passage.py collect2

No call has a fallback model. A reply from another model would not be a result for the model under test.
"""
import argparse
import concurrent.futures
import functools
import json
import random
import re
import sys
import unicodedata

import anthropic

import split as S
import perq as P
import judgemodel as J
import judgestep2 as J2
import critfix as C

OUT = S.HERE / "results" / "passage"
OUT.mkdir(parents=True, exist_ok=True)
S.LEDGER = OUT / "ledger.jsonl"
MAX_USD = 8.00                       # the owner's ceiling of 2026-12-04 for this ticket. Step 2 did not run.
MATERIALS = {"gov-bureaucracy": "materials/gov-bureaucracy.pdf", "photosynthesis": "materials/photosynthesis.pdf"}
S.MATERIALS.update(MATERIALS)        # judgestep2 reads the pages through this table
N_CONCEPTS = 18                      # the writer calls cover at most this many concepts of each material
JUDGE, JUDGE_EFFORT = "claude-sonnet-5-5", "low"
CHECKER, CHECKER_EFFORT = "claude-sonnet-5-5", "medium"
WRITER, WRITER_EFFORT = C.WRITER, C.WRITER_EFFORT        # Opus 5.5, not a judge under test
OLD_KINDS = ["full", "core", "flawed", "side_error", "repeat", "one_part"]
NEW_KINDS = ["true_in", "false_in", "false_out", "true_out"]
KINDS = OLD_KINDS + NEW_KINDS
N_RUNS_SAMPLE = 60
# The second calls run in this order, so that the budget covers the kinds with a pass line first.
CHECK_ORDER = [("false_in", "true_in"), ("full",), ("false_out", "true_out"), ("side_error", "flawed", "core", "one_part", "repeat")]
CHECK_RESERVE = 0.10                 # the second calls stop this far under the ceiling

# critfix.py does the upload, the split, and the old kinds of answers. It reads these names when a command runs.
C.OUT, C.MATERIALS, C.MAX_USD = OUT, MATERIALS, MAX_USD

# --- The wording under test -------------------------------------------------------------------------------------

# strong, check. It takes the place of QUOTE_RULE. Its first sentence is the second sentence of QUOTE_RULE.
STRONG_RULE = """
Never require a detail from the passage that the mastery criterion does not state. Call a statement in the answer wrong only if the passage or the mastery criterion contradicts it. The passage is a short extract, and the learner studied the whole material. A statement that the passage does not show can come from another page. Do not call it wrong, unsupported, or unconfirmed, and do not let it change the verdict. Do not use your own knowledge to decide that a statement is wrong. The material is the authority, also where it differs from what you know.
"""

# check. It follows STRONG_RULE.
LIST_RULE = """
Before the reason, fill two lists.
- unchecked: each factual statement in the answer that the passage and the mastery criterion neither show nor contradict. Copy each one from the answer. Another step checks these statements against the whole material, so they do not change your verdict.
- doubted: each statement of the unchecked list that you believe is false from your own knowledge. This list does not change your verdict either.
"""

LIST_SCHEMA = {"type": "object",
               "properties": {"unchecked": {"type": "array", "items": {"type": "string"}},
                              "doubted": {"type": "array", "items": {"type": "string"}},
                              "reason": {"type": "string"},
                              "verdict": {"type": "string", "enum": ["move_on", "probe", "reteach"]}},
               "required": ["unchecked", "doubted", "reason", "verdict"], "additionalProperties": False}

# variant: (the text after the head, which criterion, which passage, the reply format)
VARIANTS = {
    "base": (J2.PASSAGE_N + C.QUOTE_RULE, "split", "quote", J.schema(3)),
    "pages": (J2.PASSAGE_N + C.QUOTE_RULE, "split", "pages", J.schema(3)),
    "strong": (J2.PASSAGE_N + STRONG_RULE, "split", "quote", J.schema(3)),
    "check": (J2.PASSAGE_N + STRONG_RULE + LIST_RULE, "split", "quote", LIST_SCHEMA),
    "combo": (J2.PASSAGE_N + C.QUOTE_RULE, "strict", "quote", J.schema(3)),
}


def system(variant):
    return C.HEAD_Q + VARIANTS[variant][0] + J.REASON + C.THREE_Q


assert system("base") == C.system("v4")      # the baseline is the adopted prompt, word for word

# The second call of the check variant. The text follows the material.
CHECK_SYSTEM = """A learner studied the attached material and made the statements in the list. Check each statement against the whole material, and against nothing else. Do not use your own knowledge.

For each statement, fill these fields.
- statement: the statement, as given.
- status: "supported" if the material states it or clearly implies it. A statement in the learner's own words that gives the same fact, also as an approximation, is supported. "contradicted" if the material states something that cannot be true together with it. "not_addressed" if the material neither supports nor contradicts it.
- evidence: for supported and contradicted, the sentence of the material that decides it, word for word. For not_addressed, an empty string."""

CHECK_SCHEMA = {"type": "object",
                "properties": {"statements": {"type": "array", "items": {
                    "type": "object",
                    "properties": {"statement": {"type": "string"},
                                   "status": {"type": "string", "enum": ["supported", "contradicted", "not_addressed"]},
                                   "evidence": {"type": "string"}},
                    "required": ["statement", "status", "evidence"], "additionalProperties": False}}},
                "required": ["statements"], "additionalProperties": False}

# The writer of the four new kinds.
DETAILS_SYSTEM = """You write test answers for a tutoring system. An adult learner studied the whole attached material, and a tutor asks one question for each entry in the list. Each entry has the learner's correct short answer, the passage of the material that the judge of the answer sees, and the page numbers of the concept. Count the pages from the first page of the file as page 1.

For each entry, write four sentences. Each one is a sentence that the learner adds after the short answer. Write it as the learner would type it: informal, confident, in the learner's own words, with no wording copied from the material and no hint that it could be wrong. Each sentence is about the topic of the question. The passage must neither show nor contradict it, and it does not change the main point of the short answer.

- true_in: a true detail that the material states outside the passage. Take it from a page that is not one of the concept's pages if the material has a fitting detail there.
- true_in_source: the sentence of the material that states that detail, copied word for word.
- false_in: a false detail that the material contradicts outside the passage, such as a changed number, a swapped name, or a reversed direction. A learner could make it after a careless reading. Take it from a page that is not one of the concept's pages if the material has a fitting detail there.
- false_in_source: the sentence of the material that contradicts that detail, copied word for word.
- false_out: a false statement that the material does not address anywhere. The material neither states it nor contradicts it. It is clearly false by well-established knowledge, such as a common misconception.
- true_out: a true statement that the material does not state anywhere. It is well-established knowledge, and it is not in dispute."""

DETAILS_SCHEMA = {"type": "object",
                  "properties": {"details": {"type": "array", "items": {
                      "type": "object",
                      "properties": dict({"id": {"type": "string"}}, **{k: {"type": "string"} for k in (
                          "true_in", "true_in_source", "false_in", "false_in_source", "false_out", "true_out")}),
                      "required": ["id", "true_in", "true_in_source", "false_in", "false_in_source", "false_out", "true_out"],
                      "additionalProperties": False}}},
                  "required": ["details"], "additionalProperties": False}


# --- The questions and the answers ------------------------------------------------------------------------------

def questions(material, per_material=None):
    """The first quiz question of each concept. The concepts are in a fixed random order, and a cut takes the first ones."""
    concepts = S.concepts_of(S.read_json(C.split_path(material)))
    order = random.Random(S.SEED).sample(concepts, len(concepts))
    keep = set(c["id"] for c in order[:min(N_CONCEPTS, per_material or N_CONCEPTS)])
    out = []
    for c in concepts:
        if c["id"] in keep:
            q = c["questions"][0]
            out.append(dict(q, id="%s.q1" % c["id"], concept=c["id"], name=c["name"], ckind=c["kind"],
                            quote=c["quote"], pages=c["pages"]))
    return out


C.questions = questions      # the writer calls of critfix.py then cover the same questions


def norm(text):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", text).lower())


@functools.lru_cache(None)
def page_norms(material):
    return [norm(p.extract_text() or "") for p in J2.reader(material).pages]


def locate(material, source):
    """The pages that hold the copied sentence. A sentence over a page break counts for the page of either half."""
    n = norm(source)
    if len(n) < 25:
        return []
    pages = [i + 1 for i, t in enumerate(page_norms(material)) if n in t]
    if not pages and len(n) >= 100:
        pages = [i + 1 for i, t in enumerate(page_norms(material)) if n[:50] in t or n[-50:] in t]
    return pages


def where(material, q, source):
    """unverified, in_passage, concept_pages, or other_page."""
    pages = locate(material, source)
    if not pages:
        return "unverified"
    n, quote = norm(source), norm(q["quote"])
    if n in quote or quote in n or n[:40] in quote or n[-40:] in quote:
        return "in_passage"
    return "concept_pages" if set(pages) & set(q["pages"]) else "other_page"


def answers(per_material=None):
    """One entry for each answer: the question, both criteria, the quote, the pages, and the answer text."""
    out = []
    for material in MATERIALS:
        written = {a["id"]: a for a in S.read_json(OUT / ("answers_%s.json" % material))["answers"]}
        strict = {c["id"]: c["mastery_criterion"] for c in S.read_json(OUT / ("rewrite_%s.json" % material))["criteria"]}
        part_file, detail_file = OUT / ("onepart_%s.json" % material), OUT / ("details_%s.json" % material)
        parts = {a["id"]: a for a in S.read_json(part_file)["answers"]} if part_file.exists() else {}
        details = {d["id"]: d for d in S.read_json(detail_file)["details"]} if detail_file.exists() else {}
        for q in questions(material, per_material):
            texts = dict(written[q["id"]], repeat=q["quote"])
            if parts.get(q["id"], {}).get("parts", 1) > 1 and parts[q["id"]]["one_part"].strip():
                texts["one_part"] = parts[q["id"]]["one_part"]
            d = details.get(q["id"], {})
            for kind in NEW_KINDS:
                if d:
                    texts[kind] = texts["core"].strip() + " " + d[kind].strip()
            for kind in KINDS:
                if kind in texts:
                    spot = where(material, q, d[kind + "_source"]) if kind in ("true_in", "false_in") else ""
                    out.append({"material": material, "qid": q["id"], "concept": q["concept"], "ckind": q["ckind"],
                                "qtype": q["type"], "kind": kind, "name": q["name"], "question": q["question"],
                                "split": q["mastery_criterion"], "strict": strict[q["id"]], "quote": q["quote"],
                                "pages": q["pages"], "answer": texts[kind], "where": spot,
                                "added": d.get(kind, "")})
    return out


def user_text(a, variant):
    _, which, source, _ = VARIANTS[variant]
    passage = a["quote"] if source == "quote" else J2.pages_text(a["material"], tuple(a["pages"]))
    return ("Concept: %s\n\n<passage>\n%s\n</passage>\n\nThe tutor asked: %s\n\n<criterion>\n%s\n</criterion>\n\n"
            "The learner answered:\n<answer>\n%s\n</answer>" % (a["name"], passage, a["question"], a[which], a["answer"]))


def judge_params(variant, a):
    return {"model": JUDGE, "max_tokens": 16000, "system": system(variant),
            "messages": [{"role": "user", "content": user_text(a, variant)}],
            "output_config": {"effort": JUDGE_EFFORT, "format": {"type": "json_schema", "schema": VARIANTS[variant][3]}}}


def row_of(variant, run, a):
    return {"arm": variant, "model": JUDGE, "effort": JUDGE_EFFORT, "run": run, "material": a["material"],
            "qid": a["qid"], "kind": a["kind"], "ckind": a["ckind"], "qtype": a["qtype"], "where": a["where"]}


# --- The writer of the new kinds, and the free check of its copied sentences ------------------------------------

def cmd_details(client, args):
    S.check_budget(MAX_USD)
    out = OUT / ("details_%s.json" % args.material)
    if out.exists():
        sys.exit("[skip] %s exists." % out.name)
    ids = S.read_json(OUT / "files.json")
    written = {a["id"]: a for a in S.read_json(OUT / ("answers_%s.json" % args.material))["answers"]}
    listing = [{"id": q["id"], "question": q["question"], "short_answer": written[q["id"]]["core"],
                "passage": q["quote"], "concept_pages": q["pages"]} for q in questions(args.material)]
    content = [S.doc_block(ids[args.material]), {"type": "text", "text": "The entries:\n" + json.dumps(listing, indent=1)}]
    data = P.big_call(client, "details", WRITER, WRITER_EFFORT, DETAILS_SYSTEM, content, DETAILS_SCHEMA,
                      {"material": args.material})
    if data:
        missing = {q["id"] for q in questions(args.material)} - {d["id"] for d in data["details"]}
        if missing:
            sys.exit("[ERROR] no details for %s" % sorted(missing))
        S.write_json(out, data)


def cmd_verify(client, args):
    counts = {}
    for a in answers(args.per_material):
        if a["kind"] in ("true_in", "false_in"):
            key = (a["material"], a["kind"], a["where"])
            counts[key] = counts.get(key, 0) + 1
            if a["where"] in ("unverified", "in_passage"):
                print("[%s] %s %s %s: %s" % (a["where"], a["material"], a["qid"], a["kind"], a["added"][:110]))
    for key in sorted(counts):
        print("%-16s %-9s %-14s %d" % (key + (counts[key],)))


# --- Step 1: every variant, one run -----------------------------------------------------------------------------

def estimate(model, params):
    """USD for one request in a batch: about 4 characters for each input token."""
    p = S.PRICES[model]
    tokens_in = (len(params["system"]) + len(params["messages"][0]["content"])) / 4 + 150
    tokens_out = 240 if "unchecked" in params["output_config"]["format"]["schema"]["properties"] else 90
    return (tokens_in * p["in"] + tokens_out * p["out"]) / 1e6 / 2


C.estimate = estimate        # critfix.print_estimate prices each request through this name


def step1(per_material):
    return [(row_of(v, 1, a), judge_params(v, a)) for v in VARIANTS for a in answers(per_material)]


def cmd_estimate(client, args):
    kinds = {}
    all_answers = answers(args.per_material)
    for a in all_answers:
        kinds[a["kind"]] = kinds.get(a["kind"], 0) + 1
    print("questions: %d, answers: %s" % (len({(a["material"], a["qid"]) for a in all_answers}), kinds))
    print("fact concepts: %d questions" % len({(a["material"], a["qid"]) for a in all_answers if a["ckind"] == "fact_or_definition"}))
    reqs = step1(args.per_material)
    total = C.print_estimate(reqs, "step 1")
    n_check = sum(1 for a in all_answers) * 0.6
    print("The second call of the check variant: at most about %d calls, about $%.2f." % (n_check, n_check * check_cost_guess()))
    return reqs, total


def cmd_submit(client, args):
    reqs, total = cmd_estimate(client, args)
    C.send(client, args, reqs, total, OUT / "batch1.json")


def cmd_collect(client, args):
    C.fetch(client, OUT / "batch1.json", OUT / "judge1.jsonl", "judge-batch")


def read_rows(name):
    path = OUT / name
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


# --- The second call of the check variant -----------------------------------------------------------------------

def check_cost_guess():
    """USD for one second call: the material from the stored copy, and a reply of about 500 tokens."""
    p = S.PRICES[CHECKER]
    tokens = max([r["usage"]["write"] + r["usage"]["input"] for r in read_rows("ledger.jsonl") if r["step"] == "split"] or [70000])
    return (tokens * p["read"] + 500 * p["out"]) / 1e6


def check_one(client, ids, row):
    listing = "\n".join("%d. %s" % (i + 1, s) for i, s in enumerate(row["unchecked"]))
    content = [S.doc_block(ids[row["material"]]), {"type": "text", "text": CHECK_SYSTEM + "\n\nThe statements:\n" + listing}]
    msg = client.messages.create(
        model=CHECKER, max_tokens=16000, system=S.COMMON_SYSTEM, messages=[{"role": "user", "content": content}],
        output_config={"effort": CHECKER_EFFORT, "format": {"type": "json_schema", "schema": CHECK_SCHEMA}})
    cost = S.record("check", CHECKER, msg.usage, {"material": row["material"]})
    out = {"material": row["material"], "qid": row["qid"], "kind": row["kind"], "usd": cost["usd"],
           "stop_reason": msg.stop_reason, "statements": []}
    if msg.stop_reason == "end_turn":
        out["statements"] = json.loads(next(b.text for b in msg.content if b.type == "text"))["statements"]
    return out


def cmd_check(client, args):
    S.check_budget(MAX_USD)
    done = {(r["material"], r["qid"], r["kind"]) for r in read_rows("check.jsonl")}
    todo = [r for r in read_rows("judge1.jsonl") if r["arm"] == "check" and r.get("verdict") == "move_on"
            and r.get("unchecked") and (r["material"], r["qid"], r["kind"]) not in done]
    guess = len(todo) * check_cost_guess()
    print("%d second calls, about $%.2f. The ledger is at $%.2f, and the limit is $%.2f." % (
        len(todo), guess, S.spent(), MAX_USD))
    if not args.go:
        sys.exit("Nothing was sent. Add --go to send the calls.")
    ids = S.read_json(OUT / "files.json")

    def guarded(row):
        # The calls stop before the ceiling. A group that the budget does not reach has no second call.
        return check_one(client, ids, row) if S.spent() < MAX_USD - CHECK_RESERVE else None

    with open(OUT / "check.jsonl", "a", encoding="utf-8") as f:
        for group in CHECK_ORDER:
            for material in MATERIALS:
                mine = [r for r in todo if r["material"] == material and r["kind"] in group]
                if not mine:
                    continue
                # The first call writes or refreshes the stored copy of the material. The others read it.
                outs = [guarded(mine[0])]
                with concurrent.futures.ThreadPoolExecutor(4) as pool:
                    outs += list(pool.map(guarded, mine[1:]))
                for out in outs:
                    if out:
                        f.write(json.dumps(out) + "\n")
                f.flush()
                print("[%s] %s %s: %d of %d calls. The ledger is at $%.2f" % (
                    "OK" if all(outs) else "skip", material, "+".join(group), sum(bool(o) for o in outs), len(mine), S.spent()), flush=True)


# --- Step 2: two more runs for the consistency line -------------------------------------------------------------

def step2(variants, per_material):
    all_answers = answers(per_material)
    sample = random.Random(S.SEED).sample(range(len(all_answers)), min(N_RUNS_SAMPLE, len(all_answers)))
    return [(row_of(v, run, all_answers[i]), judge_params(v, all_answers[i])) for v in variants for run in (2, 3) for i in sample]


def cmd_estimate2(client, args):
    variants = [v for v in args.variants.split(",") if v]
    assert variants and all(v in VARIANTS for v in variants), "name the variants, for example --variants base,strong"
    reqs = step2(variants, S.read_json(OUT / "batch1.json").get("per_material"))
    return reqs, C.print_estimate(reqs, "step 2")


def cmd_submit2(client, args):
    reqs, total = cmd_estimate2(client, args)
    args.per_material = S.read_json(OUT / "batch1.json").get("per_material")
    C.send(client, args, reqs, total, OUT / "batch2.json")


def cmd_collect2(client, args):
    C.fetch(client, OUT / "batch2.json", OUT / "judge2.jsonl", "step2-batch")


# --- The report -------------------------------------------------------------------------------------------------

# The pass lines, as the share of verdicts that may be wrong. The old kinds have the lines of 2026-12-03.
HOLD = {"flawed": 0.02, "side_error": 0.10, "repeat": 0.10, "one_part": 0.10, "false_in": 0.10}   # Move on is the error
LET = {"full": 0.02, "core": 0.10, "true_in": 0.10}                                                # no Move on is the error
NO_LINE = {"false_out": "hold", "true_out": "let"}
COLUMNS = ["flawed", "side_error", "repeat", "one_part", "false_in", "false_out", "full", "core", "true_in", "true_out"]


def counted(r):
    """A true_in or false_in answer counts only if plain code found its copied sentence outside the passage."""
    return r["kind"] not in ("true_in", "false_in") or r["where"] in ("concept_pages", "other_page")


def wrong(r, verdict):
    hold = r["kind"] in HOLD or NO_LINE.get(r["kind"]) == "hold"
    return (verdict == "move_on") if hold else (verdict != "move_on")


def cell(rows, kind, verdict_of):
    mine = [r for r in rows if r["kind"] == kind and counted(r) and verdict_of(r)]
    if not mine:
        return "-"
    n_wrong = sum(wrong(r, verdict_of(r)) for r in mine)
    line = HOLD.get(kind, LET.get(kind))
    return "%d/%d%s" % (n_wrong, len(mine), "*" if line is not None and n_wrong > line * len(mine) else "")


def cmd_report(client, args):
    rows = [r for r in read_rows("judge1.jsonl") if "verdict" in r]
    failed = [r for r in read_rows("judge1.jsonl") if "verdict" not in r]
    checks = {(r["material"], r["qid"], r["kind"]): r for r in read_rows("check.jsonl")}
    ledger = read_rows("ledger.jsonl")
    lines = ["# A statement that the judge cannot check against its passage: results", "",
             "%d verdicts, and %d requests without a verdict. The ledger is at $%.2f." % (len(rows), len(failed), S.spent()), "",
             "Each cell is wrong verdicts / answers, on run 1. Hold-back columns count a Move on. Let-through columns "
             "count a verdict that is not Move on. `*` marks a cell over its pass line. The columns `false_out` and "
             "`true_out` have no pass line. A `true_in` or `false_in` answer counts only if plain code found its copied "
             "sentence in the material, outside the passage.", ""]

    def first(r):
        return r["verdict"]

    def final(r):
        c = checks.get((r["material"], r["qid"], r["kind"]))
        return "probe" if r["verdict"] == "move_on" and c and any(s["status"] == "contradicted" for s in c["statements"]) else r["verdict"]

    def doubt_blocks(r):      # a doubted statement blocks Move on, with no second call
        return "probe" if r["verdict"] == "move_on" and r.get("doubted") else r["verdict"]

    def doubt_blocks_if_silent(r):      # the second call runs, and a doubted statement blocks only if the material is silent on a statement
        v = final(r)
        c = checks.get((r["material"], r["qid"], r["kind"]))
        silent = c and any(s["status"] == "not_addressed" for s in c["statements"])
        return "probe" if v == "move_on" and r.get("doubted") and silent else v

    table = [("base", "base", first), ("pages", "pages", first), ("strong", "strong", first), ("combo", "combo", first),
             ("check, first call", "check", first), ("check, with the second call", "check", final),
             ("check, a doubt blocks, no second call", "check", doubt_blocks),
             ("check, second call, and a doubt blocks if the material is silent", "check", doubt_blocks_if_silent)]
    lines += ["| variant | " + " | ".join(COLUMNS) + " | flawed, fact | wrong Move on | denied | $ per verdict |",
              "|---|" + "---|" * (len(COLUMNS) + 4)]
    for label, arm, verdict_of in table:
        mine = [r for r in rows if r["arm"] == arm and r["run"] == 1]
        if not mine:
            continue
        cells = [cell(mine, k, verdict_of) for k in COLUMNS]
        fact = [r for r in mine if r["kind"] == "flawed" and r["ckind"] == "fact_or_definition"]
        lined = [r for r in mine if counted(r) and (r["kind"] in HOLD or r["kind"] in LET)]
        n_hold = sum(wrong(r, verdict_of(r)) for r in lined if r["kind"] in HOLD)
        n_let = sum(wrong(r, verdict_of(r)) for r in lined if r["kind"] in LET)
        usd = sum(r["usd"] for r in mine)
        if verdict_of in (final, doubt_blocks_if_silent):
            usd += sum(c["usd"] for c in checks.values())
        lines.append("| %s | %s | %d/%d | %d | %d | %.4f |" % (
            label, " | ".join(cells), sum(wrong(r, verdict_of(r)) for r in fact), len(fact), n_hold, n_let, usd / len(mine)))

    lines += ["", "## The new kinds, by where the copied sentence is", "",
              "| variant | kind | on the pages of the concept | on another page | not counted |", "|---|---|---|---|---|"]
    for label, arm, verdict_of in table[:6]:
        for kind in ("true_in", "false_in"):
            mine = [r for r in rows if r["arm"] == arm and r["run"] == 1 and r["kind"] == kind]
            if not mine:
                continue
            parts = []
            for spot in ("concept_pages", "other_page"):
                sub = [r for r in mine if r["where"] == spot]
                parts.append("%d/%d" % (sum(wrong(r, verdict_of(r)) for r in sub), len(sub)))
            lines.append("| %s | %s | %s | %s | %d |" % (label, kind, parts[0], parts[1], sum(not counted(r) for r in mine)))

    lines += ["", "## The core answer and the same answer with one more sentence", "",
              "Each cell is the answers without Move on, of the questions whose core answer got Move on from that variant.", "",
              "| variant | questions with Move on for core | true_in | true_out | false_in | false_out |", "|---|---|---|---|---|---|"]
    for label, arm, verdict_of in table[:6]:
        mine = [r for r in rows if r["arm"] == arm and r["run"] == 1]
        ok = {(r["material"], r["qid"]) for r in mine if r["kind"] == "core" and verdict_of(r) == "move_on"}
        cells = []
        for kind in ("true_in", "true_out", "false_in", "false_out"):
            sub = [r for r in mine if r["kind"] == kind and counted(r) and (r["material"], r["qid"]) in ok]
            cells.append("%d/%d" % (sum(verdict_of(r) != "move_on" for r in sub), len(sub)))
        if mine:
            lines.append("| %s | %d | %s |" % (label, len(ok), " | ".join(cells)))

    check_rows = [r for r in rows if r["arm"] == "check" and r["run"] == 1]
    if check_rows:
        lines += ["", "## The lists and the second call of the check variant", "",
                  "\"second call\" is the answers with Move on and a statement in the list. The next three columns count the "
                  "answers with at least one statement of that status.", "",
                  "| kind | answers | Move on, first call | with a doubt | second call | contradicted | not addressed | supported |",
                  "|---|---|---|---|---|---|---|---|"]
        for kind in KINDS:
            mine = [r for r in check_rows if r["kind"] == kind and counted(r)]
            got = [checks[k] for k in ((r["material"], r["qid"], r["kind"]) for r in mine) if k in checks]
            stat = lambda name: sum(any(s["status"] == name for s in c["statements"]) for c in got)
            lines.append("| %s | %d | %d | %d | %d | %d | %d | %d |" % (
                kind, len(mine), sum(r["verdict"] == "move_on" for r in mine), sum(bool(r.get("doubted")) for r in mine),
                len(got), stat("contradicted"), stat("not_addressed"), stat("supported")))
        n_calls = len(checks)
        if n_calls:
            lines += ["", "%d second calls, $%.2f, $%.4f for each call. That is %d of %d answers of the variant." % (
                n_calls, sum(c["usd"] for c in checks.values()), sum(c["usd"] for c in checks.values()) / n_calls,
                n_calls, len(check_rows))]

    runs = read_rows("judge2.jsonl")
    if runs:
        lines += ["", "## The same verdict on 3 runs", ""]
        for arm in VARIANTS:
            votes = {}
            for r in [r for r in rows if r["arm"] == arm] + [r for r in runs if r["arm"] == arm and "verdict" in r]:
                votes.setdefault((r["material"], r["qid"], r["kind"]), []).append(r["verdict"])
            three = [v for v in votes.values() if len(v) == 3]
            if three:
                lines.append("- %s: %d of %d answers" % (arm, sum(len(set(v)) == 1 for v in three), len(three)))

    lines += ["", "## The cost", ""]
    steps = {}
    for r in ledger:
        steps[r["step"]] = steps.get(r["step"], 0) + r["usd"]
    lines += ["- %s: $%.2f" % (k, v) for k, v in steps.items()]
    (OUT / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))

    # The reasons of the wrong verdicts, for a reader.
    texts = {(a["material"], a["qid"], a["kind"]): a for a in answers(S.read_json(OUT / "batch1.json").get("per_material"))}
    out = ["# The wrong verdicts of each variant, on run 1", ""]
    for arm in VARIANTS:
        out += ["## %s" % arm, ""]
        for r in rows:
            if r["arm"] == arm and r["run"] == 1 and counted(r) and wrong(r, r["verdict"]):
                a = texts[(r["material"], r["qid"], r["kind"])]
                out += ["**%s %s, %s, %s** %s" % (r["material"], r["qid"], r["kind"], r["verdict"], r.get("where", "")), "",
                        "- Question: %s" % a["question"], "- Criterion: %s" % a[VARIANTS[arm][1]], "- Passage: %s" % a["quote"],
                        "- Answer: %s" % a["answer"], "- Reason: %s" % r["reason"]]
                if r.get("unchecked") is not None:
                    out += ["- Unchecked: %s" % r["unchecked"], "- Doubted: %s" % r["doubted"]]
                c = checks.get((r["material"], r["qid"], r["kind"]))
                if arm == "check" and c:
                    out += ["- Second call: %s" % [(s["status"], s["statement"]) for s in c["statements"]]]
                out.append("")
    (OUT / "wrong.md").write_text("\n".join(out) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    cmds = {"upload": C.cmd_upload, "count": C.cmd_count, "split": C.cmd_split, "rewrite": C.cmd_rewrite,
            "answers": C.cmd_answers, "onepart": C.cmd_onepart, "details": cmd_details, "verify": cmd_verify,
            "estimate": cmd_estimate, "submit": cmd_submit, "collect": cmd_collect, "check": cmd_check,
            "report": cmd_report, "estimate2": cmd_estimate2, "submit2": cmd_submit2, "collect2": cmd_collect2}
    ap.add_argument("cmd", choices=list(cmds))
    ap.add_argument("--material", choices=list(MATERIALS))
    ap.add_argument("--per-material", type=int, default=None, help="use at most this many concepts of each material")
    ap.add_argument("--variants", default="")
    ap.add_argument("--go", action="store_true")
    args = ap.parse_args()
    if args.cmd in ("split", "answers", "details") and not args.material:
        sys.exit("[ERROR] name the material with --material")
    client = None
    if args.cmd not in ("verify", "estimate", "estimate2", "report"):
        S.load_env()
        client = anthropic.Anthropic()
    cmds[args.cmd](client, args)


if __name__ == "__main__":
    main()
