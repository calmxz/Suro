"""PROTOTYPE, throwaway. Does a mastery criterion for each quiz question fix the second question?

The question of the ticket with that name. Two forms of the one-call split, on the same three materials:

  form a: each quiz question has its own short answer and mastery criterion.
  form b: form a, plus the rule that each question asks one thing.

It also tests a question that the tutor writes later: a call writes a new question, a short answer,
and a mastery criterion from the saved quote of a concept of form b, without the material.

It reuses split.py and keeps its own results and ledger in results/perq/.

  python perq.py split --material econ-short     (both forms)
  python perq.py later                           (all materials, form b)
  python perq.py answers --material econ-short   (both forms, and the later questions)
  python perq.py batch-submit                    (add --go to send)
  python perq.py batch-collect
  python perq.py report

Run one paid command at a time. Each one checks the ledger only when it starts.
"""
import argparse
import collections
import json
import random
import sys
import threading
import time

import anthropic
import pypdf

import split as S

OUT = S.RESULTS / "perq"
S.RESULTS = OUT
S.LEDGER = OUT / "ledger.jsonl"
MODEL = "claude-sonnet-5-5"
EFFORT = "high"
PER_MATERIAL = 10
MAX_USD = 8.50                       # the owner's ceiling of 2026-12-03 for the test with two forms
S.MATERIALS.pop("article-c")
MATERIALS = list(S.MATERIALS)
FORMS = ["a", "b"]
KINDS = ["fact_or_definition", "idea", "procedure_or_calculation"]
JUDGES = [("claude-sonnet-5-5", e) for e in ("low", "medium", "high")]
ANSWER_KINDS = ["full", "core", "flawed", "side_error"]

ONE_THING = """
   - Each question asks one thing. It has one task and one question mark. Do not join two tasks with "and", and do not add a second request such as "and explain why" or "and give an example". If a concept needs two tasks, they are its two questions."""

SYSTEM = """You prepare a study material for a tutor of adult learners. Read the attached material and split it into objectives and concepts. The tutor teaches one concept at a time. A quiz then asks the questions that you write, word for word, and a judge checks each learner answer against the mastery criterion of that one question.

Use only the material. Ignore reference lists, navigation text, review questions, and exercises.

Session name
- In session_name, write a name of 2 to 6 words that tells the learner what this material is about.

Objectives
- An objective is a group of concepts that the tutor teaches together and checks with one quiz.
- If the material states its own objectives (for example a "learning objectives" list at the start of a section), use them and keep their meaning. Set from_material to true for each. Copy every stated objective that you found into stated_objectives_found, word for word.
- Write your own objectives only where the material states none.
- Each objective has 2 to 6 concepts. If a stated objective gives only one concept, join it to a neighbor objective. If it gives more than 6, split it in two.
- In builds_on, list the ids of concepts from earlier objectives that a learner needs before this objective. Leave it empty if there are none.

Concepts
- A concept is one idea that the tutor can teach and check on its own.
- The whole material has at most 30 concepts. For a long material, make each concept a broader idea.

For each concept, fill the fields in this order.

1. kind: the kind of knowledge.
   - fact_or_definition: a fact to know or a term to define.
   - idea: an idea that the learner can use to explain or to predict something.
   - procedure_or_calculation: steps to follow or a calculation to do.
2. pages: the pages of the file where the material teaches the concept. Page 1 is the first page of the file, whatever number is printed on it.
3. quote: the one passage that states the concept best. Copy one continuous run of text, word for word, of at most 60 words. Do not shorten it with "...". The passage must be on one of the pages.
4. questions: the quiz questions that check the concept. The learner answers in their own words, without the material.
   - A fact_or_definition gets one question.
   - An idea or a procedure_or_calculation gets two questions of two different types.
   - The types are explain, apply, work_a_problem, compare, and choose_and_give_reason.
   - For work_a_problem, put every number that the learner needs in the question. Use only numbers that the material states. If a problem needs a number that the material does not give, choose another type.%s
   For each question, fill these fields too.
   - short_answer: a correct answer to this question in 2 or 3 sentences. Use only the material.
   - mastery_criterion: from that short answer, take the one claim that an answer to this question must show to prove the core idea of the concept. Write it as one sentence. An answer either shows it or does not. Leave out examples, secondary points, and details. Do not use degree words such as "fully", "partly", "clearly", or "in detail". The judge treats every part of the criterion as a requirement, and it uses the criterion for this question only.

Conflicts
- In conflicts, list each statement on which parts of the material disagree with each other. Leave it empty if there are none.

Give ids as O1, O2, ... for objectives and C1, C2, ... for concepts, numbered across the whole material."""

QUESTION = {
    "type": "object",
    "properties": {"type": {"type": "string", "enum": S.QUESTION_TYPES},
                   "question": {"type": "string"},
                   "short_answer": {"type": "string"},
                   "mastery_criterion": {"type": "string"}},
    "required": ["type", "question", "short_answer", "mastery_criterion"],
    "additionalProperties": False,
}

SCHEMA = {
    "type": "object",
    "properties": {
        "session_name": {"type": "string"},
        "material_states_objectives": {"type": "boolean"},
        "stated_objectives_found": {"type": "array", "items": {"type": "string"}},
        "objectives": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "title": {"type": "string"},
                "from_material": {"type": "boolean"},
                "builds_on": {"type": "array", "items": {"type": "string"}},
                "concepts": {"type": "array", "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "name": {"type": "string"},
                        "kind": {"type": "string", "enum": KINDS},
                        "pages": {"type": "array", "items": {"type": "integer"}},
                        "quote": {"type": "string"},
                        "questions": {"type": "array", "items": QUESTION},
                    },
                    "required": ["id", "name", "kind", "pages", "quote", "questions"],
                    "additionalProperties": False,
                }},
            },
            "required": ["id", "title", "from_material", "builds_on", "concepts"],
            "additionalProperties": False,
        }},
        "conflicts": {"type": "array", "items": {"type": "string"}},
        "notes": {"type": "string"},
    },
    "required": ["session_name", "material_states_objectives", "stated_objectives_found", "objectives", "conflicts", "notes"],
    "additionalProperties": False,
}

# The tutor's later question. The call has no material: it works from what the split saved.
LATER_SYSTEM = """You are a tutor of adult learners. A learner answered the quiz questions of a concept and did not reach mastery. Write one new question for a new try on each concept in the list. A judge checks the answer against the mastery criterion that you write for your question.

For each concept you get the name, the kind, the passage from the material that states the concept, and the quiz questions that the learner already saw.

- question: a new question on the same concept. It is not a rewording of an earlier question. The learner answers in their own words, without the material. The question asks one thing: it has one task and one question mark. Use only what the passage states.
- short_answer: a correct answer to your question in 2 or 3 sentences. Use only the passage.
- mastery_criterion: from that short answer, take the one claim that an answer to your question must show to prove the core idea of the concept. Write it as one sentence. An answer either shows it or does not. Leave out examples, secondary points, and details. Do not use degree words such as "fully", "partly", "clearly", or "in detail". The judge treats every part of the criterion as a requirement."""

LATER_SCHEMA = {
    "type": "object",
    "properties": {"questions": {"type": "array", "items": {
        "type": "object",
        "properties": {"id": {"type": "string"}, "question": {"type": "string"},
                       "short_answer": {"type": "string"}, "mastery_criterion": {"type": "string"}},
        "required": ["id", "question", "short_answer", "mastery_criterion"],
        "additionalProperties": False,
    }}},
    "required": ["questions"],
    "additionalProperties": False,
}

ANSWERS_SYSTEM = S.ANSWERS_SYSTEM.replace(
    "Write three answers", "Write four answers").replace(
    "\n- flaw:", "\n- side_error: the core answer, word for word, and then one more sentence that states something wrong about "
    "another detail of the concept, which the question did not ask for. The main point stays correct, and the answer does not hint that it is wrong."
    "\n- flaw:")
assert "side_error" in ANSWERS_SYSTEM and "four answers" in ANSWERS_SYSTEM
ANSWERS_SCHEMA = json.loads(json.dumps(S.ANSWERS_SCHEMA))
ANSWERS_SCHEMA["properties"]["answers"]["items"]["properties"]["side_error"] = {"type": "string"}
ANSWERS_SCHEMA["properties"]["answers"]["items"]["required"] = ["id", "full", "core", "flawed", "flaw", "side_error"]


def split_path(material, form):
    return OUT / ("split_%s_%s.json" % (material, form))


def big_call(client, step, model, effort, system, content, schema, extra, max_tokens=64000):
    """As split.big_call, with a higher output limit. It returns None when the call did not end normally."""
    with client.messages.stream(
        model=model, max_tokens=max_tokens, system=S.COMMON_SYSTEM,
        messages=[{"role": "user", "content": content[:-1] + [{"type": "text", "text": system + "\n\n" + content[-1]["text"]}]}],
        output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
    ) as stream:
        msg = stream.get_final_message()
    row = S.record(step, model, msg.usage, extra)
    print("%s %s: %s, in %d, cached %d, out %d, $%.3f" % (
        step, " ".join(str(v) for v in extra.values()), msg.stop_reason,
        row["usage"]["input"] + row["usage"]["write"], row["usage"]["read"], row["usage"]["output"], row["usd"]), flush=True)
    if msg.stop_reason != "end_turn":
        print("[ERROR] the call stopped with %s" % msg.stop_reason, flush=True)
        return None
    return json.loads(next(b.text for b in msg.content if b.type == "text"))


def both_forms(work):
    """Runs work(form) for the two forms. Form b starts 45 seconds later, so that it reads the stored copy of the material."""
    threads = []
    for i, form in enumerate(FORMS):
        if i:
            time.sleep(45)
        t = threading.Thread(target=work, args=(form,))
        t.start()
        threads.append(t)
    for t in threads:
        t.join()


def cmd_split(client, args):
    S.check_budget(MAX_USD)
    ids = S.read_json(OUT / "files.json")

    def work(form):
        out = split_path(args.material, form)
        if out.exists():
            print("[skip] %s exists." % out.name)
            return
        system = SYSTEM % (ONE_THING if form == "b" else "")
        content = [S.doc_block(ids[args.material]), {"type": "text", "text": "Split this material."}]
        data = big_call(client, "split", MODEL, EFFORT, system, content, SCHEMA, {"material": args.material, "form": form})
        if data:
            S.write_json(out, data)

    both_forms(work)


def sample(material, form):
    """The same concepts for the answers, the later questions, and every judge."""
    concepts = S.concepts_of(S.read_json(split_path(material, form)))
    if len(concepts) > PER_MATERIAL:
        concepts = random.Random(S.SEED).sample(concepts, PER_MATERIAL)
    return concepts


def cmd_later(client, args):
    S.check_budget(MAX_USD)
    for material in MATERIALS:
        out = OUT / ("later_%s.json" % material)
        if out.exists():
            print("[skip] %s exists." % out.name)
            continue
        listing = [{"id": c["id"], "name": c["name"], "kind": c["kind"], "passage": c["quote"],
                    "earlier_questions": [q["question"] for q in c["questions"]]} for c in sample(material, "b")]
        content = [{"type": "text", "text": "The concepts:\n" + json.dumps(listing, indent=1)}]
        data = big_call(client, "later", MODEL, EFFORT, LATER_SYSTEM, content, LATER_SCHEMA, {"material": material}, 32000)
        if data:
            S.write_json(out, data)


def questions(material, form):
    """Every sampled question with its own criterion. In form b, the later question of each concept follows as 'L'."""
    later = {}
    if form == "b":
        later = {q["id"]: q for q in S.read_json(OUT / ("later_%s.json" % material))["questions"]}
    out = []
    for c in sample(material, form):
        for i, q in enumerate(c["questions"]):
            out.append(dict(q, id="%s.q%d" % (c["id"], i + 1), concept=c["id"], name=c["name"], q=str(i + 1)))
        if form == "b":
            out.append(dict(later[c["id"]], id="%s.L" % c["id"], concept=c["id"], name=c["name"], q="L", type="later"))
    return out


def cmd_answers(client, args):
    S.check_budget(MAX_USD)
    ids = S.read_json(OUT / "files.json")

    def work(form):
        out = OUT / ("answers_%s_%s.json" % (args.material, form))
        if out.exists():
            print("[skip] %s exists." % out.name)
            return
        # The writer sees the question only. It never sees a mastery criterion or a short answer.
        listing = [{"id": q["id"], "name": q["name"], "question": q["question"]} for q in questions(args.material, form)]
        content = [S.doc_block(ids[args.material]), {"type": "text", "text": "The concepts:\n" + json.dumps(listing, indent=1)}]
        data = big_call(client, "answers", S.ANSWER_MODEL, "medium", ANSWERS_SYSTEM, content, ANSWERS_SCHEMA,
                        {"material": args.material, "form": form})
        if data:
            S.write_json(out, data)

    both_forms(work)


def cases():
    out = []
    for material in MATERIALS:
        for form in FORMS:
            answers = {a["id"]: a for a in S.read_json(OUT / ("answers_%s_%s.json" % (material, form)))["answers"]}
            for q in questions(material, form):
                for kind in ANSWER_KINDS:
                    out.append({"material": material, "form": form, "concept": q["concept"], "q": q["q"], "kind": kind,
                                "text": "Concept: %s\n\nThe tutor asked: %s\n\n<criterion>\n%s\n</criterion>\n\n"
                                        "The learner answered:\n<answer>\n%s\n</answer>" % (
                                            q["name"], q["question"], q["mastery_criterion"], answers[q["id"]][kind])})
    return out


def cmd_batch_submit(client, args):
    bfile = OUT / "batch.json"
    if bfile.exists():
        sys.exit("[skip] %s exists." % bfile.name)
    index, requests, estimate = {}, [], 0.0
    for model, effort in JUDGES:
        for k in cases():
            cid = "j%05d" % len(requests)
            index[cid] = {"model": model, "effort": effort, "material": k["material"], "form": k["form"],
                          "concept": k["concept"], "q": k["q"], "kind": k["kind"]}
            requests.append({"custom_id": cid, "params": {
                "model": model, "max_tokens": 16000, "system": S.JUDGE_SYSTEM,
                "messages": [{"role": "user", "content": k["text"]}],
                "output_config": {"effort": effort, "format": {"type": "json_schema", "schema": S.JUDGE_SCHEMA}}}})
            estimate += S.PILOT_USD[(model, effort)] / 2 * 1.3
    print("%d judgments, about $%.2f as a batch. The ledger is at $%.2f, and the limit is $%.2f." % (
        len(requests), estimate, S.spent(), MAX_USD))
    if S.spent() + estimate * 1.15 > MAX_USD:
        sys.exit("[ERROR] the estimate with a 15%% margin passes the limit. Nothing was sent.")
    if not args.go:
        sys.exit("Nothing was sent. Add --go to send the batch.")
    batch = client.messages.batches.create(requests=requests)
    S.write_json(bfile, {"id": batch.id, "index": index})
    print("[OK] sent batch", batch.id)


def cmd_batch_collect(client, args):
    bfile = OUT / "batch.json"
    info = S.read_json(bfile)
    batch = client.messages.batches.retrieve(info["id"])
    print("status:", batch.processing_status, batch.request_counts)
    if batch.processing_status != "ended" or info.get("collected"):
        return
    with open(OUT / "judge.jsonl", "a", encoding="utf-8") as f:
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


# ---------- the free checks and the report ----------

def rule_check(split, n_pages):
    bad, seen = [], set()
    concepts = S.concepts_of(split)
    if len(concepts) > 30:
        bad.append("%d concepts" % len(concepts))
    for o in split["objectives"]:
        if not 2 <= len(o["concepts"]) <= 6:
            bad.append("%s has %d concepts" % (o["id"], len(o["concepts"])))
        for b in o["builds_on"]:
            if b not in seen:
                bad.append("%s builds on %s, which is not earlier" % (o["id"], b))
        for c in o["concepts"]:
            types = [q["type"] for q in c["questions"]]
            want = 1 if c["kind"] == "fact_or_definition" else 2
            if len(types) != want or len(set(types)) != len(types):
                bad.append("%s is %s with questions %s" % (c["id"], c["kind"], types))
            if not c["pages"] or any(not 1 <= p <= n_pages for p in c["pages"]):
                bad.append("%s names pages %s" % (c["id"], c["pages"]))
        seen.update(c["id"] for c in o["concepts"])
    return bad


def cmd_report(client, args):
    L = []
    ledger = [json.loads(l) for l in S.LEDGER.read_text(encoding="utf-8").splitlines() if l.strip()]
    rows = [json.loads(l) for l in (OUT / "judge.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    bad_rows = [r for r in rows if "verdict" not in r]
    rows = [r for r in rows if "verdict" in r]
    qmap = {(m, f, q["id"]): q for m in MATERIALS for f in FORMS for q in questions(m, f)}
    amap = {(m, f, a["id"]): a for m in MATERIALS for f in FORMS
            for a in S.read_json(OUT / ("answers_%s_%s.json" % (m, f)))["answers"]}

    def qid(r):
        return "%s.%s" % (r["concept"], "L" if r["q"] == "L" else "q" + r["q"])

    # One entry for each distinct answer: the verdicts of the three judges.
    by_answer = collections.defaultdict(dict)
    for r in rows:
        by_answer[(r["form"], r["q"], r["kind"], r["material"], qid(r))][r["effort"]] = r

    def group(form, q, kind):
        return {k: v for k, v in by_answer.items() if k[:3] == (form, q, kind)}

    def majority(v):
        return sum(1 for r in v.values() if r["verdict"] == "move_on") * 2 > len(v)

    L += ["# A mastery criterion for each quiz question: results", "",
          "Form a: each quiz question has its own short answer and mastery criterion. "
          "Form b: form a, plus the rule that each question asks one thing. "
          "\"Later\" is a question that a tutor call wrote for a new try, with its own criterion, from the saved quote of a concept of form b.", "",
          "The judges are Sonnet 5.5 at `low`, `medium`, and `high`, with the judge prompt of the earlier tests. "
          "An answer counts as Move on when at least two of the three judges gave Move on.", "",
          "## The splits", "", "| Material | Form | Objectives | Concepts | Questions | Rule checks | Output tokens | Cost |", "|---|---|---|---|---|---|---|---|"]
    for m in MATERIALS:
        n_pages = len(pypdf.PdfReader(str(S.HERE / S.MATERIALS[m])).pages)
        for f in FORMS:
            sp = S.read_json(split_path(m, f))
            cs = S.concepts_of(sp)
            led = [x for x in ledger if x["step"] == "split" and x["material"] == m and x["form"] == f][-1]
            bad = rule_check(sp, n_pages)
            L.append("| %s | %s | %d | %d | %d | %s | %d | $%.2f (%d tokens read from the stored copy) |" % (
                m, f, len(sp["objectives"]), len(cs), sum(len(c["questions"]) for c in cs),
                "pass" if not bad else "; ".join(bad), led["usage"]["output"], led["usd"], led["usage"]["read"]))

    L += ["", "## Move on by question, in distinct answers", "",
          "| Form | Question | Full | Core | Planted error | Core right, side detail wrong |", "|---|---|---|---|---|---|"]
    for f, q in [("a", "1"), ("a", "2"), ("b", "1"), ("b", "2"), ("b", "L")]:
        cells = []
        for kind in ANSWER_KINDS:
            g = group(f, q, kind)
            cells.append("%d of %d" % (sum(majority(v) for v in g.values()), len(g)))
        L.append("| %s | %s | %s |" % (f, {"1": "1", "2": "2", "L": "later"}[q], " | ".join(cells)))

    L += ["", "## Move on by question and judge, in verdicts", "",
          "| Form | Question | Answer | low | medium | high |", "|---|---|---|---|---|---|"]
    for f, q in [("a", "1"), ("a", "2"), ("b", "1"), ("b", "2"), ("b", "L")]:
        for kind in ANSWER_KINDS:
            g = group(f, q, kind)
            cells = []
            for e in ("low", "medium", "high"):
                vs = [v[e]["verdict"] for v in g.values() if e in v]
                cells.append("%d of %d" % (vs.count("move_on"), len(vs)))
            L.append("| %s | %s | %s | %s |" % (f, q, kind, " | ".join(cells)))

    L += ["", "## The pass line", ""]
    for f in FORMS:
        c1, c2 = group(f, "1", "core"), group(f, "2", "core")
        r1, r2 = sum(majority(v) for v in c1.values()), sum(majority(v) for v in c2.values())
        wrong = [(k, e) for k, v in by_answer.items() if k[0] == f and k[1] != "L" and k[2] == "flawed"
                 for e, r in v.items() if r["verdict"] == "move_on"]
        fails2 = len(c2) - r2
        # "At most one answer worse" compares the rates: question 2 may fail one more answer than its share at the rate of question 1.
        allowed = (len(c1) - r1) / max(len(c1), 1) * len(c2) + 1
        L += ["Form %s:" % f, "",
              "- Core answers to question 2 with Move on: %d of %d (%.0f%%). The line is 90%%. %s" % (
                  r2, len(c2), 100.0 * r2 / max(len(c2), 1), "Pass." if r2 >= 0.9 * len(c2) else "Fail."),
              "- Core answers to question 1 with Move on: %d of %d (%.0f%%). Question 2 failed %d answers, and the rate of question 1 plus one answer allows %.1f. %s" % (
                  r1, len(c1), 100.0 * r1 / max(len(c1), 1), fails2, allowed, "Pass." if fails2 <= allowed else "Fail."),
              "- Verdicts of Move on for an answer with a planted error: %d. The line is 0. %s" % (len(wrong), "Pass." if not wrong else "Fail."), ""]

    def show(title, picks):
        L.extend(["", "## " + title, ""])
        if not picks:
            L.append("None.")
        for k in sorted(picks):
            f, q, kind, m, i = k
            qq, v = qmap[(m, f, i)], by_answer[k]
            L.extend(["**%s, form %s, %s, %s answer** (%s)" % (m, f, i, kind, qq["type"]), "",
                      "- Question: %s" % qq["question"], "- Mastery criterion: %s" % qq["mastery_criterion"],
                      "- Answer: %s" % amap[(m, f, i)][kind]])
            if kind == "flawed":
                L.append("- The planted error: %s" % amap[(m, f, i)]["flaw"])
            L.extend("- %s: %s (%s)" % (e, v[e]["verdict"], v[e]["missing"]) for e in ("low", "medium", "high") if e in v)
            L.append("")

    show("Core answers without Move on from the majority",
         [k for k, v in by_answer.items() if k[2] == "core" and not majority(v)])
    show("Full answers without Move on from the majority",
         [k for k, v in by_answer.items() if k[2] == "full" and not majority(v)])
    show("Planted errors with Move on from any judge",
         [k for k, v in by_answer.items() if k[2] == "flawed" and any(r["verdict"] == "move_on" for r in v.values())])
    show("Core right, side detail wrong: answers with Move on from any judge",
         [k for k, v in by_answer.items() if k[2] == "side_error" and any(r["verdict"] == "move_on" for r in v.values())])

    L += ["", "## The cost of this test", "", "| Step | Calls | Cost |", "|---|---|---|"]
    steps = collections.defaultdict(lambda: [0, 0.0])
    for x in ledger:
        steps[x["step"]][0] += 1
        steps[x["step"]][1] += x["usd"]
    for s, (n, usd) in steps.items():
        L.append("| %s | %d | $%.2f |" % (s, n, usd))
    L.append("| Total | %d | $%.2f |" % (len(ledger), S.spent()))
    if bad_rows:
        L += ["", "%d judgments returned no verdict." % len(bad_rows)]
    (OUT / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    R = ["# Every sampled question, to read", ""]
    for m in MATERIALS:
        for f in FORMS:
            R += ["## %s, form %s" % (m, f), ""]
            for q in questions(m, f):
                R += ["- **%s** (%s) %s" % (q["id"], q["type"], q["question"]), "  - Criterion: %s" % q["mastery_criterion"]]
            R.append("")
    (OUT / "questions-to-read.md").write_text("\n".join(R) + "\n", encoding="utf-8")
    print("[OK] wrote report.md and questions-to-read.md. The ledger is at $%.2f" % S.spent())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["split", "later", "answers", "batch-submit", "batch-collect", "report"])
    ap.add_argument("--material", choices=MATERIALS)
    ap.add_argument("--go", action="store_true")
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    S.load_env()
    client = anthropic.Anthropic()
    globals()["cmd_" + args.command.replace("-", "_")](client, args)


if __name__ == "__main__":
    main()
