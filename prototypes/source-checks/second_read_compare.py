"""Compare the answer key of the pairs with the blind second read (issue 49). Plain code, and no model.

A second agent labelled the 120 pairs and did not see the answer key. Both readers are AI models of one
family, so an agreement is a check of consistency. It is not proof that a label is right. A person decides
each disagreement.

A disagreement is "decisive" when one reader says "supported" and the other does not. Only that kind can
change a count of a pass line. A disagreement between "not supported" and "contradicted" is "minor".

    python second_read_compare.py     print the disagreements and write results/second_read_compare.json
"""
import json
import pathlib

HERE = pathlib.Path(__file__).parent
INPUTS = [("block", "quote_alone"), ("paragraph", "paragraph_alone"), ("block_with_paragraph", "quote_with_paragraph")]


def compare(pair, second):
    out = []
    for key_name, second_name in INPUTS:
        want, got = pair["expected"][key_name], second[second_name]
        if want is None:
            if got != "needs_context":
                out.append({"input": key_name, "key": "needs its paragraph (not scored)", "second": got, "weight": "decisive"})
        elif got not in want:
            key_supported, second_supported = "supported" in want, got == "supported"
            weight = "decisive" if key_supported != second_supported else "minor"
            out.append({"input": key_name, "key": " or ".join(want), "second": got, "weight": weight})
    return out


def main():
    pairs = [json.loads(line) for line in (HERE / "pairs.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    second = json.loads((HERE / "results" / "second_read.json").read_text(encoding="utf-8"))
    rows = []
    for pair in pairs:
        if pair.get("changed_after_second_read"):
            # The second read saw the earlier text of this pair, so its labels do not apply to the new text.
            rows.append({"id": pair["id"], "kind": pair["kind"], "differences": [], "unsure": False,
                         "reason": "", "changed": pair["changed_after_second_read"]})
            continue
        diffs = compare(pair, second[pair["id"]])
        if diffs or second[pair["id"]].get("unsure"):
            rows.append({"id": pair["id"], "kind": pair["kind"], "differences": diffs,
                         "unsure": bool(second[pair["id"]].get("unsure")), "reason": second[pair["id"]].get("reason", "")})
    decisive = [r for r in rows if any(d["weight"] == "decisive" for d in r["differences"])]
    minor = [r for r in rows if r["differences"] and r not in decisive]
    changed = [r for r in rows if r.get("changed")]
    print("[pairs] %d, with a decisive difference: %d, with a minor difference only: %d, "
          "changed after the second read: %d, same labels: %d"
          % (len(pairs), len(decisive), len(minor), len(changed), len(pairs) - len(decisive) - len(minor) - len(changed)))
    for label, group in (("decisive", decisive), ("minor", minor)):
        for r in group:
            for d in r["differences"]:
                print("[%s] %s kind %s, %s: key '%s', second read '%s'. %s"
                      % (label, r["id"], r["kind"], d["input"], d["key"], d["second"], r["reason"]))
    for r in rows:
        if r.get("changed"):
            print("[changed] %s kind %s: %s" % (r["id"], r["kind"], r["changed"]))
    (HERE / "results" / "second_read_compare.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
