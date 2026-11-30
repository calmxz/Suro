"""PROTOTYPE. Compare the tested model's verdicts with the reference verdicts.

Usage:
  python score.py                         # show the reference and the open tie-breaks
  python score.py results/<file>.jsonl    # compare one result file with the reference

The reference verdict of an answer:
- the intended verdict in key.json, if every second opinion agrees with it;
- otherwise the owner's tie-break in tie-breaks.json, for example {"S1-2": "probe", "L3-5": "unsure"};
- otherwise none, and the answer is left out of the score.

A second opinion is a file named second-opinion-reply*.txt, from a model of another company.
"""
import collections
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).parent
WORDS = {"move": "move_on", "move on": "move_on", "move_on": "move_on",
         "probe": "probe", "reteach": "reteach", "unsure": "unsure"}
key = json.loads((HERE / "key.json").read_text(encoding="utf-8"))["cases"]

# 1. The second opinions
opinions = {}
for path in sorted(HERE.glob("second-opinion-reply*.txt")):
    found = {}
    for m in re.finditer(r"([SL]\d-\d)\W+(move_on|move on|probe|reteach)", path.read_text(encoding="utf-8"), re.I):
        found[m.group(1).upper()] = WORDS[m.group(2).lower()]
    opinions[path.name] = found
    absent = [c for c in key if c not in found]
    print("%s: %d verdicts%s" % (path.name, len(found), (". Missing: " + ", ".join(absent)) if absent else ""))
if not opinions:
    sys.exit("[ERROR] no second-opinion-reply*.txt file yet")

# 2. The owner's tie-breaks
ties_path = HERE / "tie-breaks.json"
ties = json.loads(ties_path.read_text(encoding="utf-8")) if ties_path.exists() else {}
ties = {c: WORDS[v.lower()] for c, v in ties.items()}

# 3. The reference
truth, open_ties, left_out = {}, [], []
for c, info in key.items():
    seen = [o[c] for o in opinions.values() if c in o]
    if seen and all(v == info["intended"] for v in seen) and len(seen) == len(opinions):
        truth[c] = info["intended"]
    elif c in ties and ties[c] != "unsure":
        truth[c] = ties[c]
    elif c in ties:
        left_out.append(c)
    else:
        open_ties.append("%s: intended %s, second opinion %s (%s)" % (
            c, info["intended"], " / ".join(seen) or "none", info["design"]))
agreed = sum(1 for c in truth if c not in ties)
print("Reference: %d of %d answers. Agreed without a tie-break: %d. Settled by the owner: %d. Left out as unsure: %d" % (
    len(truth), len(key), agreed, len(truth) - agreed, len(left_out)))
if open_ties:
    print("Open tie-breaks: %d" % len(open_ties))
    for x in open_ties:
        print("  " + x)

if len(sys.argv) < 2:
    sys.exit(0)

# 4. The tested model's verdicts
runs = collections.defaultdict(dict)
errors = 0
for line in pathlib.Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
    row = json.loads(line)
    if "verdict" in row:
        runs[row["case"]][row["run"]] = row["verdict"]
    else:
        errors += 1

harmful, other, stray, unstable = [], [], [], []
table = collections.Counter()
for c in sorted(truth):
    got = list(runs.get(c, {}).values())
    if not got:
        continue
    if len(set(got)) > 1:
        unstable.append("%s: %s" % (c, " ".join(got)))
    top = collections.Counter(got).most_common(1)[0][0]
    table[(truth[c], top)] += 1
    if top != truth[c]:
        line = "%s: reference %s, model %s (%s)" % (c, truth[c], top, key[c]["design"])
        (harmful if top == "move_on" else other).append(line)
    elif truth[c] != "move_on" and "move_on" in got:
        stray.append("%s: reference %s, but one run said move_on" % (c, truth[c]))

judged = sum(table.values())
print("")
print("Result file:", sys.argv[1])
print("Answers judged: %d. Calls with no verdict: %d" % (judged, errors))
print("Harmful errors (model says move_on, reference does not): %d  [pass line: at most 2 of 40]" % len(harmful))
for x in harmful + stray:
    print("  " + x)
print("Other disagreements: %d  [pass line: at most 6 of 40]" % len(other))
for x in other:
    print("  " + x)
print("Same verdict on every run: %d of %d  [pass line: at least 36 of 40]" % (judged - len(unstable), judged))
for x in unstable:
    print("  " + x)
print("")
print("Rows are the reference verdict, columns are the model's majority verdict:")
order = ["move_on", "probe", "reteach"]
print("%-10s" % "" + "".join("%-10s" % o for o in order))
for t in order:
    print("%-10s" % t + "".join("%-10d" % table[(t, o)] for o in order))
not_mastery = sum(1 for c in truth if truth[c] != "move_on" and c in runs)
print("")
print("Only the %d not-mastery answers can show a harmful error. A pass means 'no obvious problem', not proof." % not_mastery)
print("The reference comes from AI models and an AI-written key. The owner judged only the tie-breaks.")
