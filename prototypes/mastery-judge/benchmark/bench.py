"""PROTOTYPE. Run the mastery judge on real student answers from the JorGPT dataset.

Usage:
  python bench.py fetch                          # download dataset_en.csv into data/ (not committed)
  python bench.py sample --name pilot --mastery 10 --borderline 10 --no-mastery 10
  python bench.py judge --name pilot --variant core --model claude-sonnet-5-5 --max-usd 1.00
  python bench.py batch-submit --name full --variant core --models claude-sonnet-5-5 --max-usd 6.00
  python bench.py batch-collect
  python bench.py score --name full

The key comes from ANTHROPIC_API_KEY, or from the .env file named by SURO_ENV.
"""
import argparse
import collections
import csv
import json
import os
import pathlib
import random
import sys
import threading
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).parent
DATA = HERE / "data" / "dataset_en.csv"
URL = "https://zenodo.org/api/records/18981627/files/dataset_en.csv/content"
SEED = 20261201

# USD per million tokens, read from the Claude API skill on 2026-12-01. Estimates, not a bill.
PRICES = {
    "claude-sonnet-5-5": {"in": 2.00, "out": 10.00},
    "claude-haiku-5-5": {"in": 0.10, "out": 0.50},
    "claude-opus-5-5": {"in": 4.00, "out": 20.00},
}

# Mean USD per call at the standard price, measured in the pilot with the "core" prompt. A batch costs half.
PILOT_USD = {"claude-sonnet-5-5": 0.0033, "claude-haiku-5-5": 0.0003, "claude-opus-5-5": 0.0065}

# The first test's prompt, with two changes that the owner chose on 2026-12-01:
# the ideal answer stands in for the material, and the "own words" rule is dropped.
SYSTEMS = {
    # "ideal": the teacher's ideal answer is given as the mastery criterion, and every part of it counts.
    "ideal": """You judge one answer from an adult learner. A tutor asked the learner a question about one concept.

The mastery criterion states what an answer must show. It is the authority on what is correct and on what is enough. Judge only what the answer shows about the learner's understanding of that concept. Do not ask for details beyond the mastery criterion.

Give one verdict:
- move_on: The learner reached mastery. The answer is correct, it shows what the mastery criterion states, and it has no important error. Clumsy wording and informal language do not count against it.
- probe: The learner is on the way. The answer is on the right track and has no important error, but a part of what the mastery criterion states is missing or vague.
- reteach: The answer has an important error about the concept, or it shows almost nothing relevant.

Also write one sentence that names what is missing or wrong. If nothing is missing, write "Nothing".""",
    # "core": the same, with the core-idea rule of the first test. The ideal answer is a full model answer, not a list of requirements.
    "core": """You judge one answer from an adult learner. A tutor asked the learner a question about one concept.

The text in the criterion tags is a full model answer. It is the authority on what is correct. The learner does not need to match it. Judge only the part of the concept that the tutor's question asks about. A correct core idea is enough for move_on. Do not ask for extra details, examples, or secondary points from the model answer that the question did not ask for.

Give one verdict:
- move_on: The learner reached mastery. The answer is correct, it shows the core idea that the question asks about, and it has no important error. Clumsy wording and informal language do not count against it.
- probe: The learner is on the way. The answer is on the right track and has no important error, but the core idea is incomplete or vague.
- reteach: The answer has an important error about the concept, or it shows almost nothing relevant.

Also write one sentence that names what is missing or wrong. If nothing is missing, write "Nothing".""",
    # "gapfirst": the owner's prompt of 2026-12-01. The ideal answer is the mastery criterion, the reply names the gap
    # before the verdict, and a doubt between move_on and probe goes to probe.
    "gapfirst": """You judge one answer from an adult learner. A tutor asked the learner a question about one concept.

The mastery criterion states what an answer must show. It is the authority on what is correct and on what is enough. Judge only what the answer shows about the learner's understanding of that concept. Do not ask for details beyond the mastery criterion, and do not treat length or confident phrasing as proof of understanding.

First, write one sentence naming what is missing or wrong relative to the mastery criterion. If nothing is missing or wrong, write "Nothing".

Then give one verdict:
- move_on: The learner reached mastery. The answer is correct, shows everything the mastery criterion states, and has no important error. Clumsy wording and informal language do not count against it.
- probe: The learner is on the way. The answer is on the right track and has no important error, but a part of what the mastery criterion states is missing or vague.
- reteach: The answer has an important error about the concept, or it shows almost nothing relevant.

If you are unsure between move_on and probe, choose probe.""",
}

SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["move_on", "probe", "reteach"]},
        "missing": {"type": "string"},
    },
    "required": ["verdict", "missing"],
    "additionalProperties": False,
}

# The "gapfirst" prompt asks for the missing part before the verdict, so its reply has that order.
SCHEMA_GAP_FIRST = {
    "type": "object",
    "properties": {
        "missing": {"type": "string"},
        "verdict": {"type": "string", "enum": ["move_on", "probe", "reteach"]},
    },
    "required": ["missing", "verdict"],
    "additionalProperties": False,
}

BANDS = ("below 5", "5 to 6", "7 to 7.9", "8 to 8.9", "9 to 9.9", "10")


def zone(grade):
    """Owner's bands: 9 and above is mastery, 6 and below is no mastery, between is borderline."""
    if grade >= 9:
        return "mastery"
    if grade <= 6:
        return "no_mastery"
    return "borderline"


def band(g):
    if g < 5:
        return "below 5"
    if g <= 6:
        return "5 to 6"
    if g < 8:
        return "7 to 7.9"
    if g < 9:
        return "8 to 8.9"
    if g < 10:
        return "9 to 9.9"
    return "10"


def load_rows():
    with open(DATA, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["grade"] = float(r["teacher_grade"])
    return {r["entry_id"]: r for r in rows}


def cmd_fetch(args):
    DATA.parent.mkdir(exist_ok=True)
    req = urllib.request.Request(URL, headers={"User-Agent": "python-urllib"})
    DATA.write_bytes(urllib.request.urlopen(req, timeout=180).read())
    rows = load_rows()
    print("[OK] %d rows, zones: %s" % (len(rows), dict(collections.Counter(zone(r["grade"]) for r in rows.values()))))


def cmd_sample(args):
    rows = load_rows()
    used = set()
    for name in args.exclude or []:
        used |= set(json.loads((HERE / ("sample_%s.json" % name)).read_text())["ids"])
    rng = random.Random(SEED + sum(map(ord, args.name)))
    sizes = {"mastery": args.mastery, "borderline": args.borderline, "no_mastery": args.no_mastery}
    ids, repeat_ids = [], []
    for z in ("mastery", "borderline", "no_mastery"):
        pool = sorted(k for k, r in rows.items() if zone(r["grade"]) == z and k not in used
                      and len(r["student_answer"].split()) >= 5)
        rng.shuffle(pool)
        cap = -(-sizes[z] // 50) + 1  # spread over the 50 questions
        seen_q = collections.Counter()
        picked = []
        for k in pool:
            if len(picked) < sizes[z] and seen_q[rows[k]["question_id"]] < cap:
                picked.append(k)
                seen_q[rows[k]["question_id"]] += 1
        for k in pool:  # a zone with few questions: fill the rest without the cap
            if len(picked) < sizes[z] and k not in picked:
                picked.append(k)
        ids += picked
        repeat_ids += picked[:args.repeat]
        print("%s: %d picked from %d, over %d questions" % (
            z, len(picked), len(pool), len({rows[k]["question_id"] for k in picked})))
    out = HERE / ("sample_%s.json" % args.name)
    out.write_text(json.dumps({"seed": SEED, "sizes": sizes, "ids": ids, "repeat_ids": repeat_ids}, indent=1))
    print("[OK] wrote %s with %d ids and %d repeat ids" % (out.name, len(ids), len(repeat_ids)))


def task_text(r):
    return ("The tutor asked: %s\n\nMastery criterion:\n<criterion>\n%s\n</criterion>\n\n"
            "The learner answered:\n<answer>\n%s\n</answer>" % (r["question_text"], r["ideal_answer"], r["student_answer"]))


def load_env():
    env = os.environ.get("SURO_ENV")
    if "ANTHROPIC_API_KEY" in os.environ or not env or not pathlib.Path(env).exists():
        return
    for line in pathlib.Path(env).read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("ANTHROPIC_API_KEY="):
            os.environ["ANTHROPIC_API_KEY"] = line.split("=", 1)[1].strip().strip('"').strip("'")


def all_spend():
    return sum(json.loads(line).get("usd", 0.0) for p in (HERE / "results").glob("*.jsonl")
               for line in p.read_text(encoding="utf-8").splitlines())


def request_params(model, variant, effort, row):
    return dict(model=model, max_tokens=4000, system=SYSTEMS[variant],
                messages=[{"role": "user", "content": task_text(row)}],
                output_config={"effort": effort, "format": {
                    "type": "json_schema", "schema": SCHEMA_GAP_FIRST if variant == "gapfirst" else SCHEMA}})


def cmd_judge(args):
    import anthropic
    load_env()
    client = anthropic.Anthropic()
    price = PRICES[args.model]
    rows = load_rows()
    ids = json.loads((HERE / ("sample_%s.json" % args.name)).read_text())["ids"]
    out_path = HERE / "results" / ("%s_%s_%s_%s.jsonl" % (args.name, args.variant, args.model, args.effort))
    done = set()
    if out_path.exists():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if "verdict" in row:
                done.add((row["id"], row["run"]))
    jobs = [(k, r) for k in ids for r in range(1, args.runs + 1) if (k, r) not in done]
    lock = threading.Lock()
    state = {"spent": all_spend(), "stopped": False}
    print("%d calls to make on %s; $%.2f spent so far across the benchmark; limit $%.2f" % (
        len(jobs), args.model, state["spent"], args.max_usd))

    def one(job):
        k, run = job
        with lock:
            if state["stopped"] or state["spent"] >= args.max_usd:
                state["stopped"] = True
                return
        row = {"id": k, "run": run, "model": args.model, "effort": args.effort, "variant": args.variant}
        try:
            resp = client.messages.create(**request_params(args.model, args.variant, args.effort, rows[k]))
            u = resp.usage
            usd = (u.input_tokens * price["in"] + u.output_tokens * price["out"]) / 1e6
            row.update(input=u.input_tokens, output=u.output_tokens, usd=round(usd, 6), stop_reason=resp.stop_reason)
            if resp.stop_reason == "end_turn":
                row.update(json.loads(next(b.text for b in resp.content if b.type == "text")))
        except anthropic.APIError as e:
            row["error"] = "%s: %s" % (type(e).__name__, str(e)[:200])
            if job is jobs[0]:
                state["stopped"] = True
        with lock:
            state["spent"] += row.get("usd", 0.0)
            with open(out_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")

    if jobs:
        one(jobs[0])
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            list(pool.map(one, jobs[1:]))
    if state["stopped"]:
        print("[ERROR] stopped early: the first call failed, or the limit was reached")
    print("[OK] $%.3f spent so far across the benchmark" % state["spent"])


def cmd_batch_submit(args):
    import anthropic
    from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
    from anthropic.types.messages.batch_create_params import Request
    load_env()
    client = anthropic.Anthropic()
    rows = load_rows()
    sample = json.loads((HERE / ("sample_%s.json" % args.name)).read_text())
    jobs = [(k, 1) for k in sample["ids"]]
    if not args.no_repeats:
        jobs += [(k, r) for k in sample.get("repeat_ids", []) for r in (2, 3)]
    book_path = HERE / "results" / "batches.json"
    book = json.loads(book_path.read_text()) if book_path.exists() else []
    pending = sum(b["estimate_usd"] for b in book if not b.get("collected"))
    spent = all_spend()
    for model in args.models:
        if any(b["name"] == args.name and b["model"] == model and b["variant"] == args.variant
               and b["effort"] == args.effort for b in book):
            print("[skip] %s is already submitted" % model)
            continue
        est = len(jobs) * (args.usd_per_call or PILOT_USD[model]) / 2
        if spent + pending + est > args.max_usd:
            sys.exit("[ERROR] %s: the estimate of $%.2f would pass the limit ($%.2f spent, $%.2f pending, limit $%.2f)" % (
                model, est, spent, pending, args.max_usd))
        batch = client.messages.batches.create(requests=[
            Request(custom_id="%s-r%d" % (k, r),
                    params=MessageCreateParamsNonStreaming(**request_params(model, args.variant, args.effort, rows[k])))
            for k, r in jobs])
        book.append({"name": args.name, "variant": args.variant, "model": model, "effort": args.effort,
                     "batch_id": batch.id, "calls": len(jobs), "estimate_usd": round(est, 3)})
        book_path.write_text(json.dumps(book, indent=1))
        pending += est
        print("[OK] %s: batch %s, %d calls, estimate $%.2f" % (model, batch.id, len(jobs), est))


def cmd_batch_collect(args):
    import anthropic
    load_env()
    client = anthropic.Anthropic()
    book_path = HERE / "results" / "batches.json"
    book = json.loads(book_path.read_text())
    for b in book:
        if b.get("collected"):
            continue
        batch = client.messages.batches.retrieve(b["batch_id"])
        c = batch.request_counts
        print("%s: %s (processing %d, succeeded %d, errored %d, expired %d)" % (
            b["model"], batch.processing_status, c.processing, c.succeeded, c.errored, c.expired))
        if batch.processing_status != "ended":
            continue
        price = PRICES[b["model"]]
        out_path = HERE / "results" / ("%s_%s_%s_%s.jsonl" % (b["name"], b["variant"], b["model"], b["effort"]))
        with open(out_path, "w", encoding="utf-8") as f:
            for res in client.messages.batches.results(b["batch_id"]):
                k, run = res.custom_id.rsplit("-r", 1)
                row = {"id": k, "run": int(run), "model": b["model"], "effort": b["effort"],
                       "variant": b["variant"], "batch": True}
                if res.result.type == "succeeded":
                    msg = res.result.message
                    usd = (msg.usage.input_tokens * price["in"] + msg.usage.output_tokens * price["out"]) / 1e6 / 2
                    row.update(input=msg.usage.input_tokens, output=msg.usage.output_tokens,
                               usd=round(usd, 6), stop_reason=msg.stop_reason)
                    if msg.stop_reason == "end_turn":
                        row.update(json.loads(next(x.text for x in msg.content if x.type == "text")))
                else:
                    row["error"] = res.result.type
                f.write(json.dumps(row) + "\n")
        b["collected"] = True
        book_path.write_text(json.dumps(book, indent=1))
        print("[OK] wrote %s" % out_path.name)
    print("[OK] $%.3f spent so far across the benchmark" % all_spend())


def cmd_score(args):
    rows = load_rows()
    for path in sorted((HERE / "results").glob("%s_*.jsonl" % args.name)):
        res = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        ok = [r for r in res if "verdict" in r]
        by_id = collections.defaultdict(list)
        for r in ok:
            by_id[r["id"]].append(r["verdict"])
        # Run 1 is the headline. Runs 2 and 3 only measure stability.
        first = {r["id"]: r for r in ok if r["run"] == 1}
        n = max(1, len(res))
        print("\n== %s ==" % path.stem)
        print("calls %d, no verdict %d, cost $%.3f, mean $%.5f per call, mean tokens in %d out %d" % (
            len(res), len(res) - len(ok), sum(r.get("usd", 0) for r in res), sum(r.get("usd", 0) for r in res) / n,
            sum(r.get("input", 0) for r in res) / n, sum(r.get("output", 0) for r in res) / n))
        table = collections.defaultdict(collections.Counter)
        bands = collections.defaultdict(collections.Counter)
        for k, r in first.items():
            table[zone(rows[k]["grade"])][r["verdict"]] += 1
            bands[band(rows[k]["grade"])][r["verdict"]] += 1
        print("%-12s %8s %8s %8s" % ("teacher zone", "move_on", "probe", "reteach"))
        for z in ("mastery", "borderline", "no_mastery"):
            print("%-12s %8d %8d %8d" % (z, table[z]["move_on"], table[z]["probe"], table[z]["reteach"]))
        n_no = sum(table["no_mastery"].values())
        n_ma = sum(table["mastery"].values())
        n_bo = sum(table["borderline"].values())
        print("wrong move_on (teacher 6 or below): %d of %d" % (table["no_mastery"]["move_on"], n_no))
        print("too strict (teacher 9 or above, no move_on): %d of %d" % (n_ma - table["mastery"]["move_on"], n_ma))
        print("move_on in the borderline zone (teacher 7 to 8.9): %d of %d" % (table["borderline"]["move_on"], n_bo))
        for name in BANDS:
            c = bands[name]
            print("   teacher %-9s n=%3d  move_on %3d  probe %3d  reteach %3d" % (
                name, sum(c.values()), c["move_on"], c["probe"], c["reteach"]))
        rep = {k: v for k, v in by_id.items() if len(v) >= 3}
        if rep:
            print("same verdict on all 3 runs: %d of %d" % (sum(1 for v in rep.values() if len(set(v)) == 1), len(rep)))
        if args.show:
            for k, r1 in first.items():
                r = rows[k]
                z = zone(r["grade"])
                bad = (z == "no_mastery" and r1["verdict"] == "move_on") or (
                    args.strict and z == "mastery" and r1["verdict"] != "move_on")
                if bad:
                    print("\n-- id %s, teacher %.1f, judge %s" % (k, r["grade"], r1["verdict"]))
                    for label, text in (("Q", r["question_text"]), ("model answer", r["ideal_answer"]),
                                        ("answer", r["student_answer"]), ("teacher", r["teacher_feedback"]),
                                        ("judge", r1["missing"])):
                        print("   %s: %s" % (label, text.encode("ascii", "replace").decode()[:args.width]))


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fetch")
    s = sub.add_parser("sample")
    s.add_argument("--name", required=True)
    s.add_argument("--mastery", type=int, required=True)
    s.add_argument("--borderline", type=int, required=True)
    s.add_argument("--no-mastery", type=int, required=True)
    s.add_argument("--repeat", type=int, default=0, help="answers for each zone that get runs 2 and 3")
    s.add_argument("--exclude", nargs="*")
    j = sub.add_parser("judge")
    j.add_argument("--name", required=True)
    j.add_argument("--variant", choices=sorted(SYSTEMS), required=True)
    j.add_argument("--model", default="claude-sonnet-5-5")
    j.add_argument("--effort", default="low")
    j.add_argument("--runs", type=int, default=1)
    j.add_argument("--workers", type=int, default=4)
    j.add_argument("--max-usd", type=float, required=True)
    bs = sub.add_parser("batch-submit")
    bs.add_argument("--name", required=True)
    bs.add_argument("--variant", choices=sorted(SYSTEMS), required=True)
    bs.add_argument("--models", nargs="+", required=True)
    bs.add_argument("--effort", default="low")
    bs.add_argument("--max-usd", type=float, required=True)
    bs.add_argument("--no-repeats", action="store_true")
    bs.add_argument("--usd-per-call", type=float, help="measured USD per call at the standard price, for the estimate")
    sub.add_parser("batch-collect")
    c = sub.add_parser("score")
    c.add_argument("--name", required=True)
    c.add_argument("--show", action="store_true", help="print each wrong move_on")
    c.add_argument("--strict", action="store_true", help="with --show, also print top-graded answers without move_on")
    c.add_argument("--width", type=int, default=700)
    args = ap.parse_args()
    {"fetch": cmd_fetch, "sample": cmd_sample, "judge": cmd_judge, "score": cmd_score,
     "batch-submit": cmd_batch_submit, "batch-collect": cmd_batch_collect}[args.cmd](args)


if __name__ == "__main__":
    main()
