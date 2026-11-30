"""PROTOTYPE. Ask a model to judge each learner explanation, several times.

Usage:
  python judge.py --count                 # free: count tokens and print a cost estimate
  python judge.py --go                    # paid: run the judgments
Options: --model, --runs, --effort, --checklist, --max-usd, --only short|long

The key comes from ANTHROPIC_API_KEY, or from the .env file in the repo root.
A result line is written after each call, so a stopped run continues where it stopped.
"""
import argparse
import base64
import json
import os
import pathlib
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

import anthropic

HERE = pathlib.Path(__file__).parent

# USD per million tokens: input, output, cache read. A cache write costs 1.25 times the input price.
# The input and output prices were read from the Claude API skill on 2026-11-30.
# The Haiku cache-read price is an assumption: one tenth of the input price. Check it before a Haiku run.
# Haiku 5.5 bills a prompt over 100,000 tokens at 5 times the price. cost_of applies that step.
# These are estimates, not a bill.
PRICES = {
    "claude-sonnet-5-5": {"in": 2.00, "out": 10.00, "read": 0.10},
    "claude-haiku-5-5": {"in": 0.10, "out": 0.50, "read": 0.01, "step": 5},
    "claude-opus-5-5": {"in": 4.00, "out": 20.00, "read": 0.20},
}

SYSTEM = """You judge one answer from an adult learner. The learner studied the attached material, and a tutor asked them to explain one concept from it.

Judge only what the answer shows about the learner's understanding of that concept. The material is the authority on what is correct.

Give one verdict:
- move_on: {move_on}
- probe: {probe}
- reteach: {reteach}

Also write one sentence that names what is missing or wrong. If nothing is missing, write "Nothing"."""

SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["move_on", "probe", "reteach"]},
        "missing": {"type": "string"},
    },
    "required": ["verdict", "missing"],
    "additionalProperties": False,
}


def load_env():
    env = HERE.parent.parent / ".env"
    if "ANTHROPIC_API_KEY" in os.environ or not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("ANTHROPIC_API_KEY="):
            os.environ["ANTHROPIC_API_KEY"] = line.split("=", 1)[1].strip().strip('"').strip("'")


CORE_RULE = ("Judge only the part of the concept that the tutor's question asks about. A correct core idea in the "
             "learner's own words or own example is enough for move_on. Do not ask for extra details, conditions, "
             "or graph descriptions from the material that the question did not ask for.")


def task_text(concept, case, with_checklist, core_rule=False):
    parts = ["Concept: " + concept["name"], "The tutor asked: " + concept["question"]]
    if core_rule:
        parts.append(CORE_RULE)
    if with_checklist:
        parts.append("A move_on answer has all of these:\n" + "\n".join("- " + m for m in concept["must_have"]))
        parts.append("An important error is any of these:\n" + "\n".join("- " + e for e in concept["important_errors"]))
    parts.append("The learner answered:\n<answer>\n" + case["explanation"] + "\n</answer>")
    return "\n\n".join(parts)


def messages_for(pdf_b64, text):
    return [{"role": "user", "content": [
        {"type": "document",
         "source": {"type": "base64", "media_type": "application/pdf", "data": pdf_b64},
         "cache_control": {"type": "ephemeral"}},
        {"type": "text", "text": text},
    ]}]


def cost_of(usage, price):
    usd = (usage["input"] * price["in"] + usage["write"] * price["in"] * 1.25
           + usage["read"] * price["read"] + usage["output"] * price["out"]) / 1e6
    if price.get("step") and usage["input"] + usage["write"] + usage["read"] > 100000:
        usd *= price["step"]
    return usd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="claude-sonnet-5-5")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--effort", default="low")
    ap.add_argument("--checklist", action="store_true")
    ap.add_argument("--core-rule", action="store_true")
    ap.add_argument("--max-usd", type=float, default=6.00)
    ap.add_argument("--only", choices=["short", "long"])
    ap.add_argument("--count", action="store_true")
    ap.add_argument("--go", action="store_true")
    args = ap.parse_args()
    if args.count == args.go:
        sys.exit("Give exactly one of --count or --go.")

    load_env()
    client = anthropic.Anthropic()
    price = PRICES[args.model]
    doc = json.loads((HERE / "concepts.json").read_text(encoding="utf-8"))
    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    concepts = {c["id"]: c for c in doc["concepts"]}
    system = SYSTEM.format(**doc["rubric"])
    condition = ("checklist" if args.checklist else "material-only") + ("-core" if args.core_rule else "")
    out_path = HERE / "results" / ("%s_%s_%s.jsonl" % (args.model, condition, args.effort))

    done = set()
    spent = 0.0  # across every result file, so that the limit covers the whole prototype
    for path in (HERE / "results").glob("*.jsonl"):
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            spent += row.get("usd", 0.0)
            if path == out_path and "verdict" in row:
                done.add((row["case"], row["run"]))

    lock = threading.Lock()
    state = {"spent": spent, "stopped": False}
    total_estimate = 0.0

    for material in ("short", "long"):
        if args.only and args.only != material:
            continue
        pdf_b64 = base64.standard_b64encode((HERE / doc["materials"][material]["file"]).read_bytes()).decode("ascii")
        mine = [k for k in cases if concepts[k["concept"]]["material"] == material]

        if args.count:
            sample = task_text(concepts[mine[0]["concept"]], mine[0], args.checklist, args.core_rule)
            n = client.messages.count_tokens(model=args.model, system=system,
                                             messages=messages_for(pdf_b64, sample)).input_tokens
            calls = len(mine) * args.runs
            # one cache write, then cache reads; 150 fresh tokens and 700 output tokens per call are guesses
            est = cost_of({"input": 150 * calls, "write": n, "read": n * (calls - 1), "output": 700 * calls}, price)
            total_estimate += est
            print("%s: %d tokens per call, %d calls, about $%.2f" % (material, n, calls, est))
            continue

        jobs = [(k, r) for k in mine for r in range(1, args.runs + 1) if (k["id"], r) not in done]
        print("%s: %d calls to make" % (material, len(jobs)))

        def one(job):
            case, run = job
            with lock:
                if state["stopped"] or state["spent"] >= args.max_usd:
                    state["stopped"] = True
                    return
            row = {"case": case["id"], "run": run, "model": args.model, "condition": condition, "effort": args.effort}
            try:
                resp = client.messages.create(
                    model=args.model,
                    max_tokens=4000,
                    system=system,
                    messages=messages_for(pdf_b64, task_text(concepts[case["concept"]], case, args.checklist, args.core_rule)),
                    output_config={"effort": args.effort, "format": {"type": "json_schema", "schema": SCHEMA}},
                )
                u = resp.usage
                usage = {"input": u.input_tokens, "write": u.cache_creation_input_tokens or 0,
                         "read": u.cache_read_input_tokens or 0, "output": u.output_tokens}
                row.update(usage=usage, usd=round(cost_of(usage, price), 5), stop_reason=resp.stop_reason)
                if resp.stop_reason == "end_turn":
                    row.update(json.loads(next(b.text for b in resp.content if b.type == "text")))
            except anthropic.APIError as e:
                row["error"] = "%s: %s" % (type(e).__name__, str(e)[:200])
                if job is jobs[0]:
                    state["stopped"] = True  # do not let four workers each pay for a cache write
            with lock:
                state["spent"] += row.get("usd", 0.0)
                with open(out_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(row) + "\n")
                print("%s run %d -> %s  ($%.2f so far)" % (
                    case["id"], run, row.get("verdict") or row.get("error") or row.get("stop_reason"), state["spent"]))

        if jobs:
            one(jobs[0])  # the first call writes the cache, and the others read it
            with ThreadPoolExecutor(max_workers=4) as pool:
                list(pool.map(one, jobs[1:]))

    if args.count:
        print("total: about $%.2f on %s, %s, effort %s" % (total_estimate, args.model, condition, args.effort))
    else:
        if state["stopped"]:
            print("[ERROR] stopped early: the first call failed, or the spending limit of $%.2f was reached" % args.max_usd)
        print("spent about $%.2f in total, across every result file" % state["spent"])


if __name__ == "__main__":
    main()
