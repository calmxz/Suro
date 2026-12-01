"""PROTOTYPE. Run every prompt on every model at every effort level, on the same 430 answers.

The 430 answers are the pilot sample and the full sample together. A combination that already has a verdict
for an answer, from any earlier run, does not run that answer again.

Usage:
  python matrix.py status
  python matrix.py probe  --max-usd 34       # paid: 6 answers for each combination that has no cost measurement
  python matrix.py submit --max-usd 34       # paid: one batch job for each combination
  python bench.py batch-collect
  python matrix.py report
"""
import argparse
import collections
import json
import sys

import bench

VARIANTS = ("ideal", "core", "gapfirst")
MODELS = ("claude-sonnet-5-5", "claude-haiku-5-5", "claude-opus-5-5")
EFFORTS = ("low", "medium", "high", "xhigh")
RESULTS = bench.HERE / "results"


def sample_ids(name):
    return json.loads((bench.HERE / ("sample_%s.json" % name)).read_text())["ids"]


def all_ids():
    return sample_ids("pilot") + sample_ids("full")


def load_cells():
    """Run-1 verdicts for each (variant, model, effort), from every result file. The file name gives the combination."""
    cells = collections.defaultdict(dict)
    costs = collections.defaultdict(list)  # standard-price USD for each call, by (model, effort)
    for path in RESULTS.glob("*.jsonl"):
        _, variant, model, effort = path.stem.split("_")
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if "usd" in row:
                costs[(model, effort)].append(row["usd"] * (2 if row.get("batch") else 1))
            if row.get("run") == 1 and "verdict" in row:
                cells[(variant, model, effort)][row["id"]] = row
    return cells, costs


def book():
    path = RESULTS / "batches.json"
    return json.loads(path.read_text()) if path.exists() else []


def pending_ids(entry_filter):
    """Answers that a submitted batch job covers and that are not collected yet."""
    out = collections.defaultdict(set)
    for b in book():
        if not b.get("collected") and b.get("ids"):
            out[(b["variant"], b["model"], b["effort"])] |= set(b["ids"])
    return out


def combos(args):
    return [(v, m, e) for v in args.variants for m in args.models for e in args.efforts]


def cmd_status(args):
    cells, costs = load_cells()
    ids = all_ids()
    todo = 0
    for v, m, e in combos(args):
        have = sum(1 for k in ids if k in cells[(v, m, e)])
        todo += len(ids) - have
        print("%-9s %-18s %-6s %3d of %d" % (v, m, e, have, len(ids)))
    print("calls still to make: %d; spent so far: $%.2f" % (todo, bench.all_spend()))
    for (m, e), xs in sorted(costs.items()):
        print("   measured %-18s %-6s $%.5f per call at the standard price (n=%d)" % (m, e, sum(xs) / len(xs), len(xs)))


def cmd_probe(args):
    """Direct calls on the 6 probe answers, for each (model, effort) with no cost measurement, and for each new variant."""
    import anthropic
    bench.load_env()
    client = anthropic.Anthropic()
    rows = bench.load_rows()
    ids = sample_ids("probe")
    cells, costs = load_cells()
    spent = bench.all_spend()
    for v, m, e in combos(args):
        if (m, e) in costs and len(cells[(v, m, e)]) > 0:
            continue
        if (m, e) in costs and v != "gapfirst":
            continue
        path = RESULTS / ("probe_%s_%s_%s.jsonl" % (v, m, e))
        if path.exists():
            continue
        price = bench.PRICES[m]
        out = []
        for k in ids:
            if spent >= args.max_usd:
                sys.exit("[ERROR] the limit of $%.2f is reached" % args.max_usd)
            row = {"id": k, "run": 1, "model": m, "effort": e, "variant": v}
            try:
                resp = client.messages.create(**bench.request_params(m, v, e, rows[k]))
                usd = (resp.usage.input_tokens * price["in"] + resp.usage.output_tokens * price["out"]) / 1e6
                row.update(input=resp.usage.input_tokens, output=resp.usage.output_tokens, usd=round(usd, 6),
                           stop_reason=resp.stop_reason)
                if resp.stop_reason == "end_turn":
                    row.update(json.loads(next(b.text for b in resp.content if b.type == "text")))
            except anthropic.APIError as err:
                row["error"] = "%s: %s" % (type(err).__name__, str(err)[:200])
            spent += row.get("usd", 0.0)
            out.append(row)
        path.write_text("".join(json.dumps(r) + "\n" for r in out), encoding="utf-8")
        ok = [r for r in out if "verdict" in r]
        print("%-9s %-18s %-6s %d of %d verdicts, mean $%.5f per call, mean output %d tokens%s" % (
            v, m, e, len(ok), len(out), sum(r.get("usd", 0) for r in out) / len(out),
            sum(r.get("output", 0) for r in out) / len(out),
            "" if len(ok) == len(out) else "  <- " + str([r.get("error") or r.get("stop_reason") for r in out if "verdict" not in r][:2])))
    print("[OK] $%.3f spent so far across the benchmark" % spent)


def cmd_submit(args):
    import anthropic
    from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
    from anthropic.types.messages.batch_create_params import Request
    bench.load_env()
    client = anthropic.Anthropic()
    rows = bench.load_rows()
    ids = all_ids()
    cells, costs = load_cells()
    waiting = pending_ids(None)
    entries = book()
    committed = bench.all_spend() + sum(b["estimate_usd"] for b in entries if not b.get("collected"))
    plan = []
    for v, m, e in combos(args):
        need = [k for k in ids if k not in cells[(v, m, e)] and k not in waiting[(v, m, e)]]
        if not need:
            continue
        if (m, e) not in costs:
            sys.exit("[ERROR] no cost measurement for %s at %s. Run the probe first." % (m, e))
        per_call = sum(costs[(m, e)]) / len(costs[(m, e)])
        plan.append((v, m, e, need, len(need) * per_call / 2 * args.margin))
    total = sum(p[4] for p in plan)
    print("%d batch jobs, %d calls, estimate $%.2f with a margin of %.0f%%; $%.2f already spent or pending; limit $%.2f" % (
        len(plan), sum(len(p[3]) for p in plan), total, (args.margin - 1) * 100, committed, args.max_usd))
    if committed + total > args.max_usd:
        sys.exit("[ERROR] the estimate would pass the limit. Nothing was submitted.")
    if args.dry_run:
        return
    for v, m, e, need, est in plan:
        batch = client.messages.batches.create(requests=[
            Request(custom_id="%s-r1" % k,
                    params=MessageCreateParamsNonStreaming(**bench.request_params(m, v, e, rows[k])))
            for k in need])
        # A unique name for each job, so that the collected file does not replace an earlier one.
        name = "all%d" % (1 + sum(1 for b in entries if b["name"].startswith("all")))
        entries.append({"name": name, "variant": v, "model": m, "effort": e, "batch_id": batch.id,
                        "calls": len(need), "estimate_usd": round(est, 3), "ids": need})
        (RESULTS / "batches.json").write_text(json.dumps(entries, indent=1))
        print("[OK] %-9s %-18s %-6s %s, %d calls, estimate $%.2f" % (v, m, e, batch.id, len(need), est))


def cmd_report(args):
    rows = bench.load_rows()
    ids = all_ids()
    cells, _ = load_cells()
    no = [k for k in ids if bench.zone(rows[k]["grade"]) == "no_mastery"]
    ma = [k for k in ids if bench.zone(rows[k]["grade"]) == "mastery"]
    bo = [k for k in ids if bench.zone(rows[k]["grade"]) == "borderline"]
    low = [k for k in no if rows[k]["grade"] < 5]
    print("answers: %d (no mastery %d, of which below 5: %d; borderline %d; mastery %d)" % (len(ids), len(no), len(low), len(bo), len(ma)))
    print("%-9s %-18s %-6s %5s | %-14s %-9s | %-14s | %-12s" % (
        "prompt", "model", "effort", "n", "wrong move_on", "below 5", "strict (9+)", "borderline MO"))
    out = []
    for v, m, e in combos(args):
        c = cells[(v, m, e)]
        n = sum(1 for k in ids if k in c)
        if n == 0:
            continue
        mo = lambda ks: sum(1 for k in ks if k in c and c[k]["verdict"] == "move_on")
        have = lambda ks: sum(1 for k in ks if k in c)
        rec = {"variant": v, "model": m, "effort": e, "n": n, "wrong_move_on": mo(no), "no_mastery_n": have(no),
               "below5_move_on": mo(low), "below5_n": have(low), "strict": have(ma) - mo(ma), "mastery_n": have(ma),
               "borderline_move_on": mo(bo), "borderline_n": have(bo)}
        out.append(rec)
        print("%-9s %-18s %-6s %5d | %3d of %3d %4.1f%% | %2d of %3d | %3d of %3d %3.0f%% | %3d of %3d" % (
            v, m, e, n, rec["wrong_move_on"], rec["no_mastery_n"], 100 * rec["wrong_move_on"] / max(1, rec["no_mastery_n"]),
            rec["below5_move_on"], rec["below5_n"], rec["strict"], rec["mastery_n"], 100 * rec["strict"] / max(1, rec["mastery_n"]),
            rec["borderline_move_on"], rec["borderline_n"]))
    (bench.HERE / "matrix_report.json").write_text(json.dumps(out, indent=1))


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["status", "probe", "submit", "report"])
    ap.add_argument("--variants", nargs="+", default=list(VARIANTS))
    ap.add_argument("--models", nargs="+", default=list(MODELS))
    ap.add_argument("--efforts", nargs="+", default=list(EFFORTS))
    ap.add_argument("--max-usd", type=float)
    ap.add_argument("--margin", type=float, default=1.10)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    if args.cmd in ("probe", "submit") and args.max_usd is None:
        sys.exit("Give --max-usd.")
    {"status": cmd_status, "probe": cmd_probe, "submit": cmd_submit, "report": cmd_report}[args.cmd](args)


if __name__ == "__main__":
    main()
