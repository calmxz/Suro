"""Compare the answer key of the pairs with the labels of a judge that is not Claude (issue 49). No model.

The owner pastes `judge_pairs_1.md` to `judge_pairs_3.md` into another model and saves its replies, one
after the other, in `results/judge_pairs_reply.txt`. A line of a reply has this form:

    P001: quote=supported; paragraph=supported; both=supported

A disagreement is "decisive" when one side says "supported" and the other does not. Only that kind can
change a count of a pass line. The owner decides each decisive disagreement.

    python judge_pairs_compare.py     print the disagreements and write results/judge_pairs_compare.json
"""
import json
import pathlib
import re

import second_read_compare as S

HERE = pathlib.Path(__file__).parent
LINE = re.compile(r"(P\d{3})\W+quote\s*=\s*(\w+)\W+paragraph\s*=\s*(\w+)\W+both\s*=\s*(\w+)(.*)", re.I)


def main():
    pairs = [json.loads(line) for line in (HERE / "pairs.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    labels = {}
    for line in (HERE / "results" / "judge_pairs_reply.txt").read_text(encoding="utf-8").splitlines():
        m = LINE.search(line.replace("*", "").replace("`", ""))
        if m:
            labels[m.group(1).upper()] = {"quote_alone": m.group(2).lower(), "paragraph_alone": m.group(3).lower(),
                                          "quote_with_paragraph": m.group(4).lower(), "reason": m.group(5).strip(" -;:.—")}
    missing = sorted(p["id"] for p in pairs if p["id"] not in labels)
    print("[judge] %d of %d pairs have labels. Missing: %s" % (len(pairs) - len(missing), len(pairs), ", ".join(missing) or "none"))
    rows = []
    for pair in pairs:
        if pair["id"] in labels:
            diffs = S.compare(pair, labels[pair["id"]])
            if diffs:
                rows.append({"id": pair["id"], "kind": pair["kind"], "differences": diffs, "reason": labels[pair["id"]]["reason"]})
    decisive = [r for r in rows if any(d["weight"] == "decisive" for d in r["differences"])]
    print("[judge] with a decisive difference: %d, with a minor difference only: %d, same labels: %d"
          % (len(decisive), len(rows) - len(decisive), len(pairs) - len(missing) - len(rows)))
    for r in rows:
        for d in r["differences"]:
            print("[%s] %s kind %s, %s: key '%s', judge '%s'. %s"
                  % (d["weight"], r["id"], r["kind"], d["input"], d["key"], d["second"], r["reason"]))
    (HERE / "results" / "judge_pairs_compare.json").write_text(
        json.dumps({"labelled": len(pairs) - len(missing), "missing": missing, "differences": rows}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
