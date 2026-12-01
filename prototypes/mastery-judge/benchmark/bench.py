"""PROTOTYPE. Run the mastery judge on real student answers from the JorGPT dataset.

Usage:
  python bench.py fetch                          # download dataset_en.csv into data/ (not committed)
  python bench.py sample --name pilot --per-zone 10
  python bench.py judge --name pilot --model claude-sonnet-5-5 --max-usd 1.00
  python bench.py score --name pilot

The key comes from ANTHROPIC_API_KEY, or from the .env file named by SURO_ENV.
A result line is written after each call, so a stopped run continues where it stopped.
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

# The first test's prompt, with two changes that the owner chose on 2026-12-01:
# the ideal answer stands in for the material as the mastery criterion, and the "own words" rule is dropped.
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


def zone(grade):
    """Owner's bands: 9 and above is mastery, 6 and below is no mastery, between is borderline."""
    if grade >= 9:
        return "mastery"
    if grade <= 6:
        return "no_mastery"
    return "borderline"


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
    ids = []
    for z in ("mastery", "borderline", "no_mastery"):
        pool = sorted(k for k, r in rows.items() if zone(r["grade"]) == z and k not in used
                      and len(r["student_answer"].split()) >= 5)
        rng.shuffle(pool)
        seen_q = collections.Counter()
        picked = []
        for k in pool:  # spread over questions: at most ceil(n/50)+1 answers for each question
            if len(picked) == args.per_zone:
                break
            if seen_q[rows[k]["question_id"]] <= args.per_zone // 50 + (1 if z != "mastery" else 3):
                picked.append(k)
                seen_q[rows[k]["question_id"]] += 1
        ids += picked
        print("%s: %d picked from %d" % (z, len(picked), len(pool)))
    out = HERE / ("sample_%s.json" % args.name)
    out.write_text(json.dumps({"seed": SEED, "per_zone": args.per_zone, "ids": ids}, indent=1))
    print("[OK] wrote %s with %d ids" % (out.name, len(ids)))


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
    return sum(json.loads(l).get("usd", 0.0) for p in (HERE / "results").glob("*.jsonl")
               for l in p.read_text(encoding="utf-8").splitlines())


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
            resp = client.messages.create(
                model=args.model, max_tokens=4000, system=SYSTEMS[args.variant],
                messages=[{"role": "user", "content": task_text(rows[k])}],
                output_config={"effort": args.effort, "format": {"type": "json_schema", "schema": SCHEMA}},
            )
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


def cmd_score(args):
    rows = load_rows()
    for path in sorted((HERE / "results").glob("%s_*.jsonl" % args.name)):
        res = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines()]
        ok = [r for r in res if "verdict" in r]
        by_id = collections.defaultdict(list)
        for r in ok:
            by_id[r["id"]].append(r["verdict"])
        print("\n== %s ==" % path.stem)
        print("calls %d, no verdict %d, cost $%.3f, mean $%.5f per call, mean tokens in %d out %d" % (
            len(res), len(res) - len(ok), sum(r.get("usd", 0) for r in res),
            sum(r.get("usd", 0) for r in res) / max(1, len(res)),
            sum(r.get("input", 0) for r in res) / max(1, len(res)), sum(r.get("output", 0) for r in res) / max(1, len(res))))
        table = collections.defaultdict(collections.Counter)
        for k, vs in by_id.items():
            major = collections.Counter(vs).most_common(1)[0][0]
            table[zone(rows[k]["grade"])][major] += 1
        print("%-12s %8s %8s %8s" % ("teacher zone", "move_on", "probe", "reteach"))
        for z in ("mastery", "borderline", "no_mastery"):
            print("%-12s %8d %8d %8d" % (z, table[z]["move_on"], table[z]["probe"], table[z]["reteach"]))
        n_no = sum(table["no_mastery"].values())
        n_ma = sum(table["mastery"].values())
        print("wrong move_on (teacher 6 or below): %d of %d" % (table["no_mastery"]["move_on"], n_no))
        print("too strict (teacher 9 or above, no move_on): %d of %d" % (n_ma - table["mastery"]["move_on"], n_ma))
        if any(len(v) > 1 for v in by_id.values()):
            print("same verdict on every run: %d of %d" % (sum(1 for v in by_id.values() if len(set(v)) == 1), len(by_id)))
        if args.show:
            for k, vs in by_id.items():
                r = rows[k]
                major = collections.Counter(vs).most_common(1)[0][0]
                bad = (zone(r["grade"]) == "no_mastery" and major == "move_on") or (zone(r["grade"]) == "mastery" and major != "move_on")
                if bad:
                    miss = next(x["missing"] for x in ok if x["id"] == k)
                    print("\n-- id %s, teacher %.1f, judge %s" % (k, r["grade"], major))
                    for label, text in (("Q", r["question_text"]), ("criterion", r["ideal_answer"]), ("answer", r["student_answer"]),
                                        ("teacher", r["teacher_feedback"]), ("judge", miss)):
                        print("   %s: %s" % (label, text.encode("ascii", "replace").decode()[:700]))


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fetch")
    s = sub.add_parser("sample")
    s.add_argument("--name", required=True)
    s.add_argument("--per-zone", type=int, required=True)
    s.add_argument("--exclude", nargs="*")
    j = sub.add_parser("judge")
    j.add_argument("--name", required=True)
    j.add_argument("--model", default="claude-sonnet-5-5")
    j.add_argument("--effort", default="low")
    j.add_argument("--variant", choices=sorted(SYSTEMS), required=True)
    j.add_argument("--runs", type=int, default=1)
    j.add_argument("--workers", type=int, default=4)
    j.add_argument("--max-usd", type=float, required=True)
    c = sub.add_parser("score")
    c.add_argument("--name", required=True)
    c.add_argument("--show", action="store_true")
    args = ap.parse_args()
    {"fetch": cmd_fetch, "sample": cmd_sample, "judge": cmd_judge, "score": cmd_score}[args.cmd](args)


if __name__ == "__main__":
    main()
