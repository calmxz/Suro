"""PROTOTYPE, throwaway. Can one call do the whole split?

The question of the ticket "Can the split write the mastery criteria in the same call?".
One call returns the objectives, the concepts, the kind of each concept, one or two questions,
a short correct answer, the mastery criterion taken from that answer, the passage, and a session name.

It reuses split.py and keeps its own results and ledger in results/onecall/.

  python onecall.py upload
  python onecall.py split --material econ-short --run 1
  python onecall.py answers --material econ-short
  python onecall.py batch-submit            (add --go to send)
  python onecall.py batch-collect
  python onecall.py report

Run one paid command at a time. Each one checks the ledger only when it starts.
"""
import argparse
import collections
import difflib
import json
import random
import re
import sys

import anthropic
import pypdf

import split as S

OUT = S.RESULTS / "onecall"
S.RESULTS = OUT                      # files.json and the helpers of split.py now use this folder
S.LEDGER = OUT / "ledger.jsonl"
OLD = S.HERE / "results"
MODEL = "claude-sonnet-5-5"
EFFORT = "high"
PER_MATERIAL = 6
S.MATERIALS.pop("article-c")   # route C of the first prototype is not part of this test
KINDS = ["fact_or_definition", "idea", "procedure_or_calculation"]

SYSTEM = """You prepare a study material for a tutor of adult learners. Read the attached material and split it into objectives and concepts. The tutor teaches one concept at a time, and a judge later checks each learner answer against the mastery criterion of one concept.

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
4. questions: the questions that the tutor asks to check the concept. The learner answers in their own words, without the material.
   - A fact_or_definition gets one question.
   - An idea or a procedure_or_calculation gets two questions of two different types.
   - The types are explain, apply, work_a_problem, compare, and choose_and_give_reason.
   - For work_a_problem, put every number that the learner needs in the question. Use only numbers that the material states. If a problem needs a number that the material does not give, choose another type.
5. short_answer: a correct answer to the first question in 2 or 3 sentences. Use only the material.
6. mastery_criterion: from that short answer, take the one claim that an answer must show to prove the core idea of the concept. Write it as one sentence. An answer either shows it or does not. Leave out examples, secondary points, and details. Do not use degree words such as "fully", "partly", "clearly", or "in detail". The judge treats every part of the criterion as a requirement, and it uses this one criterion for every question of the concept.

Conflicts
- In conflicts, list each statement on which parts of the material disagree with each other. Leave it empty if there are none.

Give ids as O1, O2, ... for objectives and C1, C2, ... for concepts, numbered across the whole material."""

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
                        "questions": {"type": "array", "items": {
                            "type": "object",
                            "properties": {"type": {"type": "string", "enum": S.QUESTION_TYPES},
                                           "question": {"type": "string"}},
                            "required": ["type", "question"],
                            "additionalProperties": False,
                        }},
                        "short_answer": {"type": "string"},
                        "mastery_criterion": {"type": "string"},
                    },
                    "required": ["id", "name", "kind", "pages", "quote", "questions", "short_answer", "mastery_criterion"],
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


def path(material, run):
    return OUT / ("split_%s_run%d.json" % (material, run))


def cmd_upload(client, args):
    S.cmd_upload(client, args)


def cmd_split(client, args):
    S.check_budget(args.max_usd)
    out = path(args.material, args.run)
    if out.exists():
        sys.exit("[skip] %s exists." % out.name)
    ids = S.read_json(OUT / "files.json")
    content = [S.doc_block(ids[args.material]), {"type": "text", "text": "Split this material."}]
    S.write_json(out, S.big_call(client, "split-onecall", MODEL, EFFORT, SYSTEM, content, SCHEMA,
                                 {"material": args.material, "run": args.run}))


def sample(material):
    """The same 6 concepts for the answers and for every judge, from run 1."""
    concepts = S.concepts_of(S.read_json(path(material, 1)))
    if len(concepts) > PER_MATERIAL:
        concepts = random.Random(S.SEED).sample(concepts, PER_MATERIAL)
    return concepts


def cmd_answers(client, args):
    S.check_budget(args.max_usd)
    out = OUT / ("answers_%s.json" % args.material)
    if out.exists():
        sys.exit("[skip] %s exists." % out.name)
    ids = S.read_json(OUT / "files.json")
    # The writer sees the question only. It never sees a mastery criterion or a short answer.
    listing = [{"id": "%s.q%d" % (c["id"], i + 1), "name": c["name"], "question": q["question"]}
               for c in sample(args.material) for i, q in enumerate(c["questions"])]
    content = [S.doc_block(ids[args.material]), {"type": "text", "text": "The concepts:\n" + json.dumps(listing, indent=1)}]
    S.write_json(out, S.big_call(client, "answers", S.ANSWER_MODEL, "medium", S.ANSWERS_SYSTEM, content, S.ANSWERS_SCHEMA,
                                 {"material": args.material}))


def cmd_criteria2(client, args):
    """The two-call form on the same concepts: a second call writes the short answer and then the criterion."""
    S.check_budget(args.max_usd)
    out = OUT / ("criteria2_%s.json" % args.material)
    if out.exists():
        sys.exit("[skip] %s exists." % out.name)
    ids = S.read_json(OUT / "files.json")
    listing = [{"id": c["id"], "name": c["name"], "question": c["questions"][0]["question"]}
               for c in S.concepts_of(S.read_json(path(args.material, 1)))]
    content = [S.doc_block(ids[args.material]), {"type": "text", "text": "The concepts:\n" + json.dumps(listing, indent=1)}]
    S.write_json(out, S.big_call(client, "criteria2", MODEL, EFFORT, S.CRITERIA_SYSTEM, content, S.CRITERIA_SCHEMA,
                                 {"material": args.material}))


def cases(two=False):
    out = []
    for material in S.MATERIALS:
        answers = {a["id"]: a for a in S.read_json(OUT / ("answers_%s.json" % material))["answers"]}
        crit2 = {c["id"]: c["mastery_criterion"] for c in S.read_json(OUT / ("criteria2_%s.json" % material))["concepts"]} if two else {}
        for c in sample(material):
            c = dict(c, mastery_criterion=crit2.get(c["id"], c["mastery_criterion"]))
            for i, q in enumerate(c["questions"]):
                qid = "%s.q%d" % (c["id"], i + 1)
                for kind in ("full", "core", "flawed"):
                    out.append({"material": material, "concept": c["id"], "q": i + 1, "kind": kind,
                                "text": "Concept: %s\n\nThe tutor asked: %s\n\n<criterion>\n%s\n</criterion>\n\n"
                                        "The learner answered:\n<answer>\n%s\n</answer>" % (
                                            c["name"], q["question"], c["mastery_criterion"], answers[qid][kind])})
    return out


def cmd_batch_submit(client, args):
    bfile = OUT / ("batch2.json" if args.two else "batch.json")
    if bfile.exists():
        sys.exit("[skip] %s exists." % bfile.name)
    index, requests, estimate = {}, [], 0.0
    for model, effort in (S.SETTINGS[:5] if args.two else S.SETTINGS):   # the paired test uses the Sonnet 5.5 judges only
        for k in cases(args.two):
            cid = "j%05d" % len(requests)
            index[cid] = {"model": model, "effort": effort, "material": k["material"], "concept": k["concept"],
                          "q": k["q"], "kind": k["kind"]}
            requests.append({"custom_id": cid, "params": {
                "model": model, "max_tokens": 16000, "system": S.JUDGE_SYSTEM,
                "messages": [{"role": "user", "content": k["text"]}],
                "output_config": {"effort": effort, "format": {"type": "json_schema", "schema": S.JUDGE_SCHEMA}}}})
            estimate += S.PILOT_USD[(model, effort)] / 2 * 1.3   # the first batch cost 1.3 times the pilot figure
    print("%d judgments, about $%.2f as a batch. The ledger is at $%.2f, and the limit is $%.2f." % (
        len(requests), estimate, S.spent(), args.max_usd))
    if S.spent() + estimate * 1.15 > args.max_usd:
        sys.exit("[ERROR] the estimate with a 15%% margin passes the limit. Nothing was sent.")
    if not args.go:
        sys.exit("Nothing was sent. Add --go to send the batch.")
    batch = client.messages.batches.create(requests=requests)
    S.write_json(bfile, {"id": batch.id, "index": index})
    print("[OK] sent batch", batch.id)


def cmd_batch_collect(client, args):
    bfile = OUT / ("batch2.json" if args.two else "batch.json")
    info = S.read_json(bfile)
    batch = client.messages.batches.retrieve(info["id"])
    print("status:", batch.processing_status, batch.request_counts)
    if batch.processing_status != "ended" or info.get("collected"):
        return
    with open(OUT / ("judge2.jsonl" if args.two else "judge.jsonl"), "a", encoding="utf-8") as f:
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

def norm(text):
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def page_texts(material):
    reader = pypdf.PdfReader(str(S.HERE / S.MATERIALS[material]))
    return [norm(p.extract_text() or "") for p in reader.pages]


def quote_check(material, split):
    """exact: on a named page. near: on a page next to a named page, or across two pages. other: elsewhere. no: not found."""
    pages = page_texts(material)
    rows = []
    for c in S.concepts_of(split):
        q = norm(c["quote"])
        named = [p for p in c["pages"] if 1 <= p <= len(pages)]
        where = [i + 1 for i, t in enumerate(pages) if q and q in t]
        if any(p in where for p in named):
            r = "exact"
        elif where:
            r = "near" if any(abs(w - p) <= 1 for w in where for p in named) else "other"
        elif q and q in "".join(pages):
            r = "near"
        else:
            r = "no"
        rows.append((c["id"], r, c["pages"], where))
    return rows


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


def words(text):
    return len(text.split())


def match_runs(a, b):
    """Pairs each concept of run 1 with the most similar unused concept of run 2. The measure is the name, and the pair must share a page."""
    pairs, used = [], set()
    scored = sorted(((difflib.SequenceMatcher(None, x["name"].lower(), y["name"].lower()).ratio(), i, j)
                     for i, x in enumerate(a) for j, y in enumerate(b)
                     if set(x["pages"]) & set(y["pages"])), reverse=True)
    done = set()
    for score, i, j in scored:
        if score < 0.5 or i in done or j in used:
            continue
        done.add(i)
        used.add(j)
        pairs.append((a[i], b[j], score))
    return pairs


def cmd_report(client, args):
    L = []
    ledger = [json.loads(l) for l in S.LEDGER.read_text(encoding="utf-8").splitlines() if l.strip()]
    old_ledger = [json.loads(l) for l in (OLD / "ledger.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]

    def old_cost(step, material):
        return sum(r["usd"] for r in old_ledger if r["step"] == step and r["model"] == MODEL and r.get("material") == material)

    L += ["# The one-call split: results", "", "## The splits", "",
          "| Material | Run | Session name | Objectives | Concepts | Facts | Ideas | Procedures | Quiz questions | Words in a criterion | Output tokens | Cost | Two calls cost |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for m in S.MATERIALS:
        for run in (1, 2):
            if not path(m, run).exists():
                continue
            s = S.read_json(path(m, run))
            cs = S.concepts_of(s)
            k = collections.Counter(c["kind"] for c in cs)
            row = next(r for r in ledger if r["step"] == "split-onecall" and r["material"] == m and r["run"] == run)
            L.append("| `%s` | %d | %s | %d | %d | %d | %d | %d | %d | %.0f | %d | $%.2f | $%.2f |" % (
                m, run, s["session_name"], len(s["objectives"]), len(cs), k[KINDS[0]], k[KINDS[1]], k[KINDS[2]],
                sum(len(c["questions"]) for c in cs), sum(words(c["mastery_criterion"]) for c in cs) / len(cs),
                row["usage"]["output"], row["usd"], old_cost("split", m) + old_cost("criteria", m)))
    L += ["", "The two-call cost is the first prototype: the split, and then the criteria call. It had no kind, no second question, no passage, and no session name.",
          "", "Quiz questions for each objective, run 1:", ""]
    for m in S.MATERIALS:
        if path(m, 1).exists():
            s = S.read_json(path(m, 1))
            L.append("- `%s`: %s" % (m, ", ".join(str(sum(len(c["questions"]) for c in o["concepts"])) for o in s["objectives"])))

    L += ["", "## The rule checks and the quotes", "",
          "| Material | Run | Rule problems | Quote on a named page | On a neighbor page or across two pages | On another page | Not found |", "|---|---|---|---|---|---|---|"]
    detail = []
    for m in S.MATERIALS:
        n_pages = len(page_texts(m))
        for run in (1, 2):
            if not path(m, run).exists():
                continue
            s = S.read_json(path(m, run))
            bad = rule_check(s, n_pages)
            qc = quote_check(m, s)
            n = collections.Counter(r for _, r, _, _ in qc)
            L.append("| `%s` | %d | %s | %d of %d | %d | %d | %d |" % (m, run, len(bad) or "none", n["exact"], len(qc), n["near"], n["other"], n["no"]))
            detail += ["- `%s` run %d: %s" % (m, run, b) for b in bad]
            detail += ["- `%s` run %d: the quote of %s is `%s`. It names pages %s, and the text is on pages %s." % (m, run, cid, r, pg, wh or "none")
                       for cid, r, pg, wh in qc if r != "exact"]
    L += [""] + detail

    if (OUT / "judge.jsonl").exists():
        rows = [json.loads(l) for l in (OUT / "judge.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        ok = [r for r in rows if "verdict" in r]
        L += ["", "## The judge", "", "%d judgments, and %d of them gave no verdict." % (len(rows), len(rows) - len(ok)), "",
              "| Judge | Effort | Full answer gets Move on | Core answer gets Move on | Planted error gets Move on |", "|---|---|---|---|---|"]

        def frac(sel):
            sel = list(sel)
            return "%d of %d" % (sum(r["verdict"] == "move_on" for r in sel), len(sel))

        for model, effort in S.SETTINGS:
            mine = [r for r in ok if r["model"] == model and r["effort"] == effort]
            L.append("| %s | %s | %s | %s | %s |" % (model, effort, *(frac(r for r in mine if r["kind"] == k) for k in ("full", "core", "flawed"))))
        son = [r for r in ok if r["model"] == MODEL]
        L += ["", "Core answers, Sonnet 5.5 judges only: %s. All nine settings: %s." % (
                  frac(r for r in son if r["kind"] == "core"), frac(r for r in ok if r["kind"] == "core")),
              "", "| Answers to | Full | Core | Planted error |", "|---|---|---|---|"]
        for q in (1, 2):
            L.append("| Question %d, Sonnet 5.5 judges | %s | %s | %s |" % (q, *(frac(r for r in son if r["q"] == q and r["kind"] == k) for k in ("full", "core", "flawed"))))
            L.append("| Question %d, all nine settings | %s | %s | %s |" % (q, *(frac(r for r in ok if r["q"] == q and r["kind"] == k) for k in ("full", "core", "flawed"))))
        denied = collections.Counter((r["material"], r["concept"]) for r in son if r["kind"] == "core" and r["verdict"] != "move_on")
        n_crit = len({(r["material"], r["concept"]) for r in ok})
        L += ["", "The Sonnet 5.5 denials of a core answer come from %d of %d criteria: %s." % (
            len(denied), n_crit, ", ".join("`%s` %s with %d" % (m, c, n) for (m, c), n in sorted(denied.items())) or "none")]
        L += ["", "| Material | Core answer gets Move on, all nine settings |", "|---|---|"]
        for m in S.MATERIALS:
            L.append("| `%s` | %s |" % (m, frac(r for r in ok if r["material"] == m and r["kind"] == "core")))
        L += ["", "Each line below is one answer that did not get the expected verdict, with the number of settings out of nine.", ""]
        miss = collections.defaultdict(list)
        for r in ok:
            if (r["kind"] == "flawed") == (r["verdict"] == "move_on"):
                miss[(r["material"], r["concept"], r["q"], r["kind"])].append(r)
        for (m, cid, q, kind), rs in sorted(miss.items()):
            c = next(c for c in S.concepts_of(S.read_json(path(m, 1))) if c["id"] == cid)
            a = next(a for a in S.read_json(OUT / ("answers_%s.json" % m))["answers"] if a["id"] == "%s.q%d" % (cid, q))
            L += ["- `%s` %s, question %d, %s answer: %d of 9." % (m, cid, q, kind, len(rs)),
                  "  - Question: %s" % c["questions"][q - 1]["question"],
                  "  - Criterion: %s" % c["mastery_criterion"],
                  "  - Answer: %s" % a[kind],
                  "  - A judge said: %s" % rs[0]["missing"]]

    if (OUT / "judge2.jsonl").exists():
        two_all = [json.loads(l) for l in (OUT / "judge2.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        two = {(r["effort"], r["material"], r["concept"], r["q"], r["kind"]): r for r in two_all if "verdict" in r}
        one = {(r["effort"], r["material"], r["concept"], r["q"], r["kind"]): r for r in son
               if (r["effort"], r["material"], r["concept"], r["q"], r["kind"]) in two}
        L += ["", "## The paired test: the criterion from the same call against the criterion from a second call", "",
              "The concepts, the questions, the answers, and the five Sonnet 5.5 judge settings are the same. Only the mastery criterion differs. "
              "The second call got the first question of each concept, as in the first prototype. "
              "%d of %d judgments of the second form gave no verdict, and both forms leave them out." % (len(two_all) - len(two), len(two_all)), "",
              "| Form | Answers to | Full gets Move on | Core gets Move on | Planted error gets Move on |", "|---|---|---|---|---|"]
        for name, rows in (("One call", one), ("Two calls", two)):
            for q in (1, 2):
                L.append("| %s | Question %d | %s | %s | %s |" % (name, q, *(frac(r for r in rows.values() if r["q"] == q and r["kind"] == k) for k in ("full", "core", "flawed"))))
        L += ["", "| Material | Concept | Question | Answer | Expected verdicts of 5, one call | Two calls |", "|---|---|---|---|---|---|"]
        keys = sorted({k[1:] for k in two})
        for m, cid, q, kind in keys:
            def good(rows):
                rs = [r for k, r in rows.items() if k[1:] == (m, cid, q, kind)]
                return sum((r["verdict"] == "move_on") != (kind == "flawed") for r in rs), len(rs)
            a, b = good(one), good(two)
            if a[0] < a[1] or b[0] < b[1]:
                L.append("| `%s` | %s | %d | %s | %d of %d | %d of %d |" % (m, cid, q, kind, *a, *b))
        L += ["", "| Material | Words in a criterion, one call | Two calls | Cost, one call | Cost, two calls with the same outputs |", "|---|---|---|---|---|"]
        for m in S.MATERIALS:
            cs = S.concepts_of(S.read_json(path(m, 1)))
            c2 = {c["id"]: c["mastery_criterion"] for c in S.read_json(OUT / ("criteria2_%s.json" % m))["concepts"]}
            a = next(r["usd"] for r in ledger if r["step"] == "split-onecall" and r["material"] == m and r["run"] == 1)
            b = next(r["usd"] for r in ledger if r["step"] == "criteria2" and r["material"] == m)
            L.append("| `%s` | %.0f | %.0f | $%.2f | $%.2f or more |" % (m, sum(words(c["mastery_criterion"]) for c in cs) / len(cs),
                                                                 sum(words(c2[c["id"]]) for c in cs) / len(cs), a, a + b))
        L += ["", "The two-call cost here is the one-call split plus the second call. A real first call would write no criterion, so it would cost a little less.",
              "", "The criteria of the judge sample, side by side:", ""]
        for m in S.MATERIALS:
            c2 = {c["id"]: c["mastery_criterion"] for c in S.read_json(OUT / ("criteria2_%s.json" % m))["concepts"]}
            for c in sample(m):
                L += ["- `%s` %s %s" % (m, c["id"], c["name"]), "  - One call: %s" % c["mastery_criterion"], "  - Two calls: %s" % c2[c["id"]]]

    L += ["", "## Do two runs give the same kind?", ""]
    for m in S.MATERIALS:
        if not (path(m, 1).exists() and path(m, 2).exists()):
            continue
        a, b = (S.concepts_of(S.read_json(path(m, r))) for r in (1, 2))
        pairs = match_runs(a, b)
        same = sum(x["kind"] == y["kind"] for x, y, _ in pairs)
        L += ["`%s`: run 1 has %d concepts, and run 2 has %d. %d pairs match by name and page. %d of them have the same kind." % (m, len(a), len(b), len(pairs), same), ""]
        L += ["- %s (%s) and %s (%s)" % (x["name"], x["kind"], y["name"], y["kind"]) for x, y, _ in pairs if x["kind"] != y["kind"]]
        L.append("")

    by = collections.defaultdict(float)
    for r in ledger:
        by[r["step"]] += r["usd"]
    L += ["## The cost of this test", ""] + ["- %s: $%.2f" % kv for kv in sorted(by.items())] + ["- Total: $%.2f" % sum(by.values())]
    (OUT / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    # The file for the owner to read: every concept of run 1.
    R = ["# The one-call splits to read, run 1", ""]
    for m in S.MATERIALS:
        if not path(m, 1).exists():
            continue
        s = S.read_json(path(m, 1))
        picked = {c["id"] for c in sample(m)}
        R += ["## `%s`: %s" % (m, s["session_name"]), ""]
        for o in s["objectives"]:
            R += ["### %s %s%s" % (o["id"], o["title"], "" if o["from_material"] else " (written by the model)"), ""]
            for c in o["concepts"]:
                R += ["**%s %s**%s" % (c["id"], c["name"], " (in the judge sample)" if c["id"] in picked else ""), "",
                      "- Kind: %s" % c["kind"], "- Pages: %s" % ", ".join(map(str, c["pages"])), "- Quote: \"%s\"" % c["quote"]]
                R += ["- Question %d (%s): %s" % (i + 1, q["type"], q["question"]) for i, q in enumerate(c["questions"])]
                R += ["- Short answer: %s" % c["short_answer"], "- Mastery criterion: %s" % c["mastery_criterion"], ""]
        if s["conflicts"]:
            R += ["Conflicts:"] + ["- " + x for x in s["conflicts"]] + [""]
        if s["notes"]:
            R += ["Notes: " + s["notes"], ""]
    (OUT / "splits-to-read.md").write_text("\n".join(R) + "\n", encoding="utf-8")
    print("[OK] wrote report.md and splits-to-read.md. The ledger is at $%.2f" % S.spent())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["upload", "split", "answers", "criteria2", "batch-submit", "batch-collect", "report"])
    ap.add_argument("--material", choices=list(S.MATERIALS))
    ap.add_argument("--run", type=int, default=1)
    ap.add_argument("--go", action="store_true")
    ap.add_argument("--two", action="store_true")
    ap.add_argument("--max-usd", type=float, default=8.00)
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    S.load_env()
    client = anthropic.Anthropic()
    globals()["cmd_" + args.command.replace("-", "_")](client, args)


if __name__ == "__main__":
    main()
