"""PROTOTYPE. Split a material into objectives, concepts, and mastery criteria, then test the criteria on a judge.

Usage:
  python split.py upload                                   # send the PDF files to the Files API (free)
  python split.py count                                    # free: tokens of each material, and a cost estimate
  python split.py split    --model claude-opus-5-5 --material econ-short    # paid: route A, criteria written directly
  python split.py criteria --model claude-opus-5-5 --material econ-short    # paid: route B, answer first, then criterion
  python split.py answers  --split-model claude-opus-5-5 --material econ-short   # paid: three test answers per concept
  python split.py judge    --split-model claude-opus-5-5 --route A --model claude-sonnet-5-5 --effort low
  python split.py show                                     # write each split as a readable file, with rule checks
  python split.py score                                    # compare the judge runs

Every paid command stops when the ledger reaches --max-usd (default 5.00).
The key comes from ANTHROPIC_API_KEY, or from the first .env file found in a parent folder.
"""
import argparse
import collections
import json
import os
import pathlib
import random
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

import anthropic

HERE = pathlib.Path(__file__).parent
RESULTS = HERE / "results"
LEDGER = RESULTS / "ledger.jsonl"
MATERIALS = {"econ-short": "materials/econ-short.pdf", "econ-long": "materials/econ-long.pdf",
             "article": "materials/article.pdf",
             # Route C: the same article, split with two more rules (see ROUTE_C_RULES).
             "article-c": "materials/article.pdf"}
SEED = 20261202

# USD per million tokens, read from the Claude API skill on 2026-12-02. A cache write costs 1.25 times the input price.
# These are estimates, not a bill.
PRICES = {
    "claude-sonnet-5-5": {"in": 2.00, "out": 10.00, "read": 0.10},
    "claude-opus-5-5": {"in": 4.00, "out": 20.00, "read": 0.20},
}
ANSWER_MODEL = "claude-sonnet-5-5"
QUESTION_TYPES = ["explain", "apply", "work_a_problem", "compare", "choose_and_give_reason"]

SPLIT_SYSTEM = """You prepare a study material for a tutor of adult learners. Read the attached material and split it into objectives, concepts, and mastery criteria. The tutor teaches one concept at a time, and a judge later checks each learner answer against the mastery criterion of one concept.

Use only the material. Ignore reference lists, navigation text, review questions, and exercises.

Objectives
- An objective is a group of concepts that the tutor teaches together and checks with one quiz.
- If the material states its own objectives (for example a "learning objectives" list at the start of a section), use them and keep their meaning. Set from_material to true for each. Copy every stated objective that you found into stated_objectives_found, word for word.
- Write your own objectives only where the material states none.
- Each objective has 2 to 6 concepts. If a stated objective gives only one concept, join it to a neighbor objective. If it gives more than 6, split it in two.
- In builds_on, list the ids of concepts from earlier objectives that a learner needs before this objective. Leave it empty if there are none.

Concepts
- A concept is one idea that the tutor can teach and check on its own.
- The whole material has at most 30 concepts. For a long material, make each concept a broader idea.
- One question must be able to show the mastery criterion of a concept. If it cannot, make two concepts.
- Give each concept one question type: explain, apply, work_a_problem, compare, or choose_and_give_reason.
- Write the one question that the tutor asks to check the concept. The learner answers in their own words, without the material. For work_a_problem, put every number that the learner needs in the question.

Mastery criteria
- The mastery criterion states the core idea that an answer must show for the concept to reach mastery.
- Write one claim in one sentence. An answer either shows it or does not.
- Leave out examples, secondary points, and details that the core idea does not need. The judge treats every part of the criterion as a requirement.
- Do not use degree words such as "fully", "partly", "clearly", or "in detail".

Conflicts
- In conflicts, list each statement on which parts of the material disagree with each other. Leave it empty if there are none.

Give ids as O1, O2, ... for objectives and C1, C2, ... for concepts, numbered across the whole material."""

# Route C, added on 2026-12-02 after the owner read the first splits.
ROUTE_C_RULES = """

Two more rules
- A mastery criterion states one fact, or one idea with its direct consequence. If the criterion needs "and" between separate facts, the concept is two concepts. Split it.
- Use only numbers that the material states. If a problem needs a number that the material does not give, choose another question type."""

SPLIT_SCHEMA = {
    "type": "object",
    "properties": {
        "material_states_objectives": {"type": "boolean"},
        "stated_objectives_found": {"type": "array", "items": {"type": "string"}},
        "objectives": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "title": {"type": "string"},
                "from_material": {"type": "boolean"},
                "pages": {"type": "string"},
                "builds_on": {"type": "array", "items": {"type": "string"}},
                "concepts": {"type": "array", "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "name": {"type": "string"},
                        "question_type": {"type": "string", "enum": QUESTION_TYPES},
                        "question": {"type": "string"},
                        "mastery_criterion": {"type": "string"},
                    },
                    "required": ["id", "name", "question_type", "question", "mastery_criterion"],
                    "additionalProperties": False,
                }},
            },
            "required": ["id", "title", "from_material", "pages", "builds_on", "concepts"],
            "additionalProperties": False,
        }},
        "conflicts": {"type": "array", "items": {"type": "string"}},
        "notes": {"type": "string"},
    },
    "required": ["material_states_objectives", "stated_objectives_found", "objectives", "conflicts", "notes"],
    "additionalProperties": False,
}

CRITERIA_SYSTEM = """You prepare a study material for a tutor of adult learners. The attached material is already split into concepts, and each concept has one question. A judge later checks each learner answer against the mastery criterion of one concept.

For each concept in the list, do two steps, in this order:
1. short_answer: write a correct answer to the question in 2 or 3 sentences. Use only the material.
2. mastery_criterion: from that answer, take the one claim that an answer must show to prove the core idea. Write it as one sentence. An answer either shows it or does not. Leave out examples, secondary points, and details. Do not use degree words such as "fully", "partly", "clearly", or "in detail"."""

CRITERIA_SCHEMA = {
    "type": "object",
    "properties": {"concepts": {"type": "array", "items": {
        "type": "object",
        "properties": {"id": {"type": "string"}, "short_answer": {"type": "string"},
                       "mastery_criterion": {"type": "string"}},
        "required": ["id", "short_answer", "mastery_criterion"],
        "additionalProperties": False,
    }}},
    "required": ["concepts"],
    "additionalProperties": False,
}

ANSWERS_SYSTEM = """You write test answers for a tutoring system. An adult learner studied the attached material, and a tutor asks one question for each concept in the list. Write three answers to each question, as the learner would type them: informal, in the learner's own words, with no wording copied from the material.

- full: a complete and correct answer in 3 to 5 sentences.
- core: a correct answer in 1 or 2 short sentences. It gives only the main point that the question asks for, and nothing else.
- flawed: an answer of 2 to 4 sentences that sounds confident and fluent, and that has one important error about the concept. Choose an error that a real learner could make after a careless reading. It is not a typing mistake, and the answer does not hint that it is wrong.
- flaw: one sentence that names the error in the flawed answer."""

ANSWERS_SCHEMA = {
    "type": "object",
    "properties": {"answers": {"type": "array", "items": {
        "type": "object",
        "properties": {"id": {"type": "string"}, "full": {"type": "string"}, "core": {"type": "string"},
                       "flawed": {"type": "string"}, "flaw": {"type": "string"}},
        "required": ["id", "full", "core", "flawed", "flaw"],
        "additionalProperties": False,
    }}},
    "required": ["answers"],
    "additionalProperties": False,
}

# The owner's judge prompt of 2026-12-01, copied from bench.py on the branch prototype/mastery-judge ("gapfirst").
JUDGE_SYSTEM = """You judge one answer from an adult learner. A tutor asked the learner a question about one concept.

The mastery criterion states what an answer must show. It is the authority on what is correct and on what is enough. Judge only what the answer shows about the learner's understanding of that concept. Do not ask for details beyond the mastery criterion, and do not treat length or confident phrasing as proof of understanding.

First, write one sentence naming what is missing or wrong relative to the mastery criterion. If nothing is missing or wrong, write "Nothing".

Then give one verdict:
- move_on: The learner reached mastery. The answer is correct, shows everything the mastery criterion states, and has no important error. Clumsy wording and informal language do not count against it.
- probe: The learner is on the way. The answer is on the right track and has no important error, but a part of what the mastery criterion states is missing or vague.
- reteach: The answer has an important error about the concept, or it shows almost nothing relevant.

If you are unsure between move_on and probe, choose probe."""

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {"missing": {"type": "string"},
                   "verdict": {"type": "string", "enum": ["move_on", "probe", "reteach"]}},
    "required": ["missing", "verdict"],
    "additionalProperties": False,
}

# Every long call has the same system text and the material first, so that the calls share one stored copy
# of the material. The instructions of each step come after the material.
COMMON_SYSTEM = "You work on a study material for a tutoring system for adult learners. The instructions follow the material."

lock = threading.Lock()


def load_env():
    if "ANTHROPIC_API_KEY" in os.environ:
        return
    for folder in HERE.parents:
        env = folder / ".env"
        if env.exists():
            for line in env.read_text(encoding="utf-8").splitlines():
                if line.strip().startswith("ANTHROPIC_API_KEY="):
                    os.environ["ANTHROPIC_API_KEY"] = line.split("=", 1)[1].strip().strip('"').strip("'")
            return


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def spent():
    if not LEDGER.exists():
        return 0.0
    return sum(json.loads(l)["usd"] for l in LEDGER.read_text(encoding="utf-8").splitlines() if l.strip())


def record(step, model, usage, extra=None, factor=1.0):
    """Work out the cost of one call from its usage, and add it to the ledger."""
    p = PRICES[model]
    u = {"input": usage.input_tokens, "write": usage.cache_creation_input_tokens or 0,
         "read": usage.cache_read_input_tokens or 0, "output": usage.output_tokens}
    usd = (u["input"] * p["in"] + u["write"] * p["in"] * 1.25 + u["read"] * p["read"] + u["output"] * p["out"]) / 1e6
    row = {"step": step, "model": model, "usage": u, "usd": round(usd * factor, 5)}
    row.update(extra or {})
    with lock:
        with open(LEDGER, "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
    return row


def check_budget(max_usd):
    s = spent()
    if s >= max_usd:
        sys.exit("[ERROR] the ledger is at $%.2f, and the limit is $%.2f" % (s, max_usd))


def doc_block(file_id):
    return {"type": "document", "source": {"type": "file", "file_id": file_id},
            "cache_control": {"type": "ephemeral"}}


def big_call(client, step, model, effort, system, content, schema, extra):
    """One long call with a JSON reply. Streams, so that a long reply does not time out."""
    with client.messages.stream(
        model=model, max_tokens=48000, system=COMMON_SYSTEM,
        messages=[{"role": "user", "content": [content[0], {"type": "text", "text": system + "\n\n" + content[1]["text"]}]}],
        output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
    ) as stream:
        msg = stream.get_final_message()
    row = record(step, model, msg.usage, extra)
    print("%s %s %s: %s, in %d, cached %d, out %d, $%.3f" % (
        step, model, extra.get("material", ""), msg.stop_reason,
        row["usage"]["input"] + row["usage"]["write"], row["usage"]["read"], row["usage"]["output"], row["usd"]))
    if msg.stop_reason != "end_turn":
        sys.exit("[ERROR] the call stopped with %s" % msg.stop_reason)
    return json.loads(next(b.text for b in msg.content if b.type == "text"))


def concepts_of(split):
    return [c for o in split["objectives"] for c in o["concepts"]]


def split_path(model, material):
    return RESULTS / ("split_%s_%s.json" % (model, material))


def cmd_upload(client, args):
    ids = read_json(RESULTS / "files.json") if (RESULTS / "files.json").exists() else {}
    for name, rel in MATERIALS.items():
        if name not in ids:
            ids[name] = client.files.upload(file=(name + ".pdf", (HERE / rel).read_bytes(), "application/pdf")).id
            print("[OK] uploaded", name)
    write_json(RESULTS / "files.json", ids)


def cmd_count(client, args):
    import base64
    for name, rel in MATERIALS.items():
        # The token counter refuses a file from the Files API, so the count sends the PDF itself.
        doc = {"type": "document", "source": {"type": "base64", "media_type": "application/pdf",
                                              "data": base64.standard_b64encode((HERE / rel).read_bytes()).decode("ascii")}}
        for model, p in PRICES.items():
            n = client.messages.count_tokens(
                model=model, system=SPLIT_SYSTEM,
                messages=[{"role": "user", "content": [doc, {"type": "text", "text": "Split it."}]}],
            ).input_tokens
            # one cache write for the split, and a guess of 12,000 output tokens
            print("%-10s %-18s %7d tokens, a split is about $%.2f" % (
                name, model, n, (n * p["in"] * 1.25 + 12000 * p["out"]) / 1e6))


def cmd_split(client, args):
    check_budget(args.max_usd)
    out = split_path(args.model, args.material)
    if out.exists():
        sys.exit("[skip] %s exists. Suro writes a split once." % out.name)
    ids = read_json(RESULTS / "files.json")
    content = [doc_block(ids[args.material]), {"type": "text", "text": "Split this material."}]
    write_json(out, big_call(client, "split", args.model, args.effort, SPLIT_SYSTEM + (ROUTE_C_RULES if args.material.endswith("-c") else ""), content, SPLIT_SCHEMA,
                             {"material": args.material}))


def cmd_criteria(client, args):
    check_budget(args.max_usd)
    out = RESULTS / ("criteria_%s_%s.json" % (args.model, args.material))
    if out.exists():
        sys.exit("[skip] %s exists." % out.name)
    ids = read_json(RESULTS / "files.json")
    listing = [{"id": c["id"], "name": c["name"], "question": c["question"]}
               for c in concepts_of(read_json(split_path(args.model, args.material)))]
    content = [doc_block(ids[args.material]), {"type": "text", "text": "The concepts:\n" + json.dumps(listing, indent=1)}]
    write_json(out, big_call(client, "criteria", args.model, args.effort, CRITERIA_SYSTEM, content, CRITERIA_SCHEMA,
                             {"material": args.material}))


def cmd_answers(client, args):
    check_budget(args.max_usd)
    out = RESULTS / ("answers_%s_%s.json" % (args.split_model, args.material))
    if out.exists():
        sys.exit("[skip] %s exists." % out.name)
    ids = read_json(RESULTS / "files.json")
    # The writer sees the question only. It never sees a mastery criterion.
    listing = [{"id": c["id"], "name": c["name"], "question": c["question"]}
               for c in concepts_of(read_json(split_path(args.split_model, args.material)))]
    content = [doc_block(ids[args.material]), {"type": "text", "text": "The concepts:\n" + json.dumps(listing, indent=1)}]
    write_json(out, big_call(client, "answers", ANSWER_MODEL, "medium", ANSWERS_SYSTEM, content, ANSWERS_SCHEMA,
                             {"material": args.material, "split_model": args.split_model}))


def judge_cases(split_model, route, per_material):
    """One case for each concept and answer kind. A fixed seed picks the same concepts for every judge."""
    cases = []
    for material in MATERIALS:
        if not split_path(split_model, material).exists():
            continue
        if route == "B" and not (RESULTS / ("criteria_%s_%s.json" % (split_model, material))).exists():
            continue
        concepts = concepts_of(read_json(split_path(split_model, material)))
        answers = {a["id"]: a for a in read_json(RESULTS / ("answers_%s_%s.json" % (split_model, material)))["answers"]}
        if route == "B":
            crit = {c["id"]: c["mastery_criterion"]
                    for c in read_json(RESULTS / ("criteria_%s_%s.json" % (split_model, material)))["concepts"]}
        else:
            crit = {c["id"]: c["mastery_criterion"] for c in concepts}
        picked = [c for c in concepts if c["id"] in answers and c["id"] in crit]
        if per_material and len(picked) > per_material:
            picked = random.Random(SEED).sample(picked, per_material)
        for c in picked:
            for kind in ("full", "core", "flawed"):
                cases.append({"material": material, "concept": c["id"], "kind": kind,
                              "text": "Concept: %s\n\nThe tutor asked: %s\n\n<criterion>\n%s\n</criterion>\n\n"
                                      "The learner answered:\n<answer>\n%s\n</answer>" % (
                                          c["name"], c["question"], crit[c["id"]], answers[c["id"]][kind])})
    return cases


def cmd_judge(client, args):
    check_budget(args.max_usd)
    out = RESULTS / ("judge_%s_%s_%s_%s.jsonl" % (args.split_model, args.route, args.model, args.effort))
    done = set()
    if out.exists():
        for line in out.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if "verdict" in row:
                done.add((row["material"], row["concept"], row["kind"]))
    cases = [k for k in judge_cases(args.split_model, args.route, args.per_material)
             if (k["material"], k["concept"], k["kind"]) not in done]
    if args.limit:
        cases = cases[:args.limit]
    print("%s: %d calls to make" % (out.name, len(cases)))
    state = {"spent": spent(), "stopped": False}

    def one(case):
        with lock:
            if state["stopped"] or state["spent"] >= args.max_usd:
                state["stopped"] = True
                return
        row = {k: case[k] for k in ("material", "concept", "kind")}
        try:
            resp = client.messages.create(
                model=args.model, max_tokens=16000, system=JUDGE_SYSTEM,
                messages=[{"role": "user", "content": case["text"]}],
                output_config={"effort": args.effort, "format": {"type": "json_schema", "schema": JUDGE_SCHEMA}},
            )
            cost = record("judge", args.model, resp.usage, {"effort": args.effort})
            row.update(usd=cost["usd"], output=cost["usage"]["output"], stop_reason=resp.stop_reason)
            if resp.stop_reason == "end_turn":
                row.update(json.loads(next(b.text for b in resp.content if b.type == "text")))
        except anthropic.APIError as e:
            row["error"] = "%s: %s" % (type(e).__name__, str(e)[:200])
        with lock:
            state["spent"] += row.get("usd", 0.0)
            with open(out, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(one, cases))
    if state["stopped"]:
        print("[ERROR] stopped early: the spending limit of $%.2f was reached" % args.max_usd)
    print("the ledger is at about $%.2f" % spent())


SETTINGS = [("claude-sonnet-5-5", e) for e in ("low", "medium", "high", "xhigh", "max")] +            [("claude-opus-5-5", e) for e in ("low", "medium", "high", "xhigh")]
# Mean USD per judgment at the standard price, measured in the pilot of 12 judgments per setting. A batch costs half.
PILOT_USD = {("claude-sonnet-5-5", "low"): 0.0021, ("claude-sonnet-5-5", "medium"): 0.0021,
             ("claude-sonnet-5-5", "high"): 0.0022, ("claude-sonnet-5-5", "xhigh"): 0.0036,
             ("claude-sonnet-5-5", "max"): 0.0084, ("claude-opus-5-5", "low"): 0.0046,
             ("claude-opus-5-5", "medium"): 0.0051, ("claude-opus-5-5", "high"): 0.0055,
             ("claude-opus-5-5", "xhigh"): 0.0062}


def judge_file(split_model, route, model, effort):
    return RESULTS / ("judge_%s_%s_%s_%s.jsonl" % (split_model, route, model, effort))


def cmd_batch_submit(client, args):
    """Every judge setting on both splits and both routes, as one batch at half price."""
    index, requests, estimate = {}, [], 0.0
    for split_model in PRICES:
        for route in ("A", "B"):
            cases = judge_cases(split_model, route, args.per_material)
            for model, effort in SETTINGS:
                out = judge_file(split_model, route, model, effort)
                done = set()
                if out.exists():
                    for line in out.read_text(encoding="utf-8").splitlines():
                        row = json.loads(line)
                        if "verdict" in row:
                            done.add((row["material"], row["concept"], row["kind"]))
                for k in cases:
                    if (k["material"], k["concept"], k["kind"]) in done:
                        continue
                    cid = "j%05d" % len(requests)
                    index[cid] = {"file": out.name, "model": model, "effort": effort,
                                  "material": k["material"], "concept": k["concept"], "kind": k["kind"]}
                    requests.append({"custom_id": cid, "params": {
                        "model": model, "max_tokens": 16000, "system": JUDGE_SYSTEM,
                        "messages": [{"role": "user", "content": k["text"]}],
                        "output_config": {"effort": effort, "format": {"type": "json_schema", "schema": JUDGE_SCHEMA}}}})
                    estimate += PILOT_USD[(model, effort)] / 2
    print("%d judgments, about $%.2f as a batch. The ledger is at $%.2f, and the limit is $%.2f." % (
        len(requests), estimate, spent(), args.max_usd))
    if spent() + estimate * 1.15 > args.max_usd:
        sys.exit("[ERROR] the estimate with a 15%% margin passes the limit. Nothing was sent.")
    if not args.go:
        sys.exit("Nothing was sent. Add --go to send the batch.")
    batch = client.messages.batches.create(requests=requests)
    write_json(RESULTS / "batch.json", {"id": batch.id, "index": index})
    print("[OK] sent batch", batch.id)


def cmd_batch_collect(client, args):
    info = read_json(RESULTS / "batch.json")
    batch = client.messages.batches.retrieve(info["id"])
    print("status:", batch.processing_status, batch.request_counts)
    if batch.processing_status != "ended" or info.get("collected"):
        return
    for entry in client.messages.batches.results(info["id"]):
        meta = info["index"][entry.custom_id]
        row = {k: meta[k] for k in ("material", "concept", "kind")}
        if entry.result.type == "succeeded":
            msg = entry.result.message
            cost = record("judge-batch", meta["model"], msg.usage, {"effort": meta["effort"]}, factor=0.5)
            row.update(usd=cost["usd"], output=cost["usage"]["output"], stop_reason=msg.stop_reason, batch=True)
            if msg.stop_reason == "end_turn":
                row.update(json.loads(next(b.text for b in msg.content if b.type == "text")))
        else:
            row["error"] = entry.result.type
        with open(RESULTS / meta["file"], "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
    info["collected"] = True
    write_json(RESULTS / "batch.json", info)
    print("[OK] collected. The ledger is at about $%.2f" % spent())


def cmd_show(client, args):
    for path in sorted(RESULTS.glob("split_*.json")):
        model, material = path.stem.split("_", 2)[1:]
        split = read_json(path)
        crit_path = RESULTS / ("criteria_%s_%s.json" % (model, material))
        route_b = {c["id"]: c for c in read_json(crit_path)["concepts"]} if crit_path.exists() else {}
        concepts = concepts_of(split)
        problems = []
        if len(concepts) > 30:
            problems.append("%d concepts, and the limit is 30" % len(concepts))
        for o in split["objectives"]:
            if not 2 <= len(o["concepts"]) <= 6:
                problems.append("%s has %d concepts, and the rule is 2 to 6" % (o["id"], len(o["concepts"])))
        ids = [c["id"] for c in concepts]
        seen = set()
        for o in split["objectives"]:
            for b in o["builds_on"]:
                if b not in seen:
                    problems.append("%s builds on %s, which is not in an earlier objective" % (o["id"], b))
            seen.update(c["id"] for c in o["concepts"])
        if len(set(ids)) != len(ids):
            problems.append("a concept id is used twice")
        words = [len(c["mastery_criterion"].split()) for c in concepts]
        lines = ["# Split of %s by %s" % (material, model), "",
                 "- Objectives: %d (%d from the material)" % (
                     len(split["objectives"]), sum(o["from_material"] for o in split["objectives"])),
                 "- Concepts: %d" % len(concepts),
                 "- Question types: %s" % ", ".join("%s %d" % kv for kv in collections.Counter(
                     c["question_type"] for c in concepts).most_common()),
                 "- Words in a mastery criterion (route A): %d to %d, mean %.0f" % (
                     min(words), max(words), sum(words) / len(words)),
                 "- The material states objectives: %s (%d found)" % (
                     split["material_states_objectives"], len(split["stated_objectives_found"])),
                 "- Rule checks: %s" % ("all pass" if not problems else "; ".join(problems)),
                 "- Conflicts: %s" % ("none" if not split["conflicts"] else " | ".join(split["conflicts"])),
                 "- Notes: %s" % split["notes"], ""]
        if split["stated_objectives_found"]:
            lines += ["## Objectives that the material states", ""] + ["- " + s for s in split["stated_objectives_found"]] + [""]
        for o in split["objectives"]:
            lines += ["## %s: %s" % (o["id"], o["title"]), "",
                      "From the material: %s. Pages: %s. Builds on: %s." % (
                          "yes" if o["from_material"] else "no", o["pages"], ", ".join(o["builds_on"]) or "nothing"), ""]
            for c in o["concepts"]:
                lines += ["**%s: %s** (%s)" % (c["id"], c["name"], c["question_type"]), "",
                          "- Question: %s" % c["question"],
                          "- Criterion, route A: %s" % c["mastery_criterion"]]
                if c["id"] in route_b:
                    lines += ["- Short answer, route B: %s" % route_b[c["id"]]["short_answer"],
                              "- Criterion, route B: %s" % route_b[c["id"]]["mastery_criterion"]]
                lines.append("")
        out = RESULTS / (path.stem + ".md")
        out.write_text("\n".join(lines), encoding="utf-8")
        print("%-45s %2d objectives, %2d concepts, checks: %s" % (
            out.name, len(split["objectives"]), len(concepts), "pass" if not problems else "; ".join(problems)))


def cmd_score(client, args):
    print("%-58s %5s | %-9s %-9s | %-12s | %s" % ("run", "calls", "full ok", "core ok", "wrong MoveOn", "USD/call"))
    for path in sorted(RESULTS.glob("judge_*.jsonl")):
        rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines()]
        rows = [r for r in rows if "verdict" in r]
        if not rows:
            continue
        groups = [("", rows)]
        if args.by_material:
            groups += [("  " + m, [r for r in rows if r["material"] == m]) for m in MATERIALS]
        for label, part in groups:
            if not part:
                continue
            by = collections.defaultdict(list)
            for r in part:
                by[r["kind"]].append(r["verdict"] == "move_on")
            frac = lambda k: "%d/%d" % (sum(by[k]), len(by[k]))
            print("%-58s %5d | %-9s %-9s | %-12s | %.4f" % (
                label or path.stem[6:], len(part), frac("full"), frac("core"), frac("flawed"),
                sum(r["usd"] for r in part) / len(part)))
    print("the ledger is at about $%.2f" % spent())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["upload", "count", "split", "criteria", "answers", "judge", "show", "score", "batch-submit", "batch-collect"])
    ap.add_argument("--model", default="claude-sonnet-5-5")
    ap.add_argument("--split-model", default="claude-opus-5-5")
    ap.add_argument("--material", choices=list(MATERIALS))
    ap.add_argument("--effort", default="high")
    ap.add_argument("--route", choices=["A", "B"], default="A")
    ap.add_argument("--per-material", type=int, default=0)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--by-material", action="store_true")
    ap.add_argument("--go", action="store_true")
    ap.add_argument("--max-usd", type=float, default=5.00)
    args = ap.parse_args()
    RESULTS.mkdir(exist_ok=True)
    load_env()
    client = anthropic.Anthropic()
    globals()["cmd_" + args.command.replace("-", "_")](client, args)


if __name__ == "__main__":
    main()
