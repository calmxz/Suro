"""PROTOTYPE. Compare the model's verdicts with the owner's verdicts.

Usage: python score.py results/<file>.jsonl
The owner's verdicts come from blind.md and review.md.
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

# 1. The owner's verdicts
owner = {}
for name in ("blind.md", "review.md"):
    case = None
    for line in (HERE / name).read_text(encoding="utf-8").splitlines():
        m = re.match(r"^### (\S+)", line)
        if m:
            case = m.group(1)
        m = re.match(r"^Your verdict:\s*(.*)$", line)
        if m and case:
            word = m.group(1).strip().strip("*`.").lower()
            if word:
                if word not in WORDS:
                    sys.exit("[ERROR] %s: cannot read the verdict '%s'" % (case, word))
                owner[case] = WORDS[word]

missing = [c for c in key if c not in owner]
if missing:
    print("[ERROR] no owner verdict yet for:", ", ".join(missing))
unsure = [c for c in owner if owner[c] == "unsure"]
overruled = [c for c in owner if owner[c] not in ("unsure", key[c]["intended"])]
print("Owner verdicts: %d of %d. Unsure: %d. Different from the intended verdict: %d" % (
    len(owner), len(key), len(unsure), len(overruled)))
for c in overruled:
    tag = "blind" if key[c]["blind"] else "seen"
    print("  %s (%s): intended %s, owner %s" % (c, tag, key[c]["intended"], owner[c]))
blind_done = [c for c in owner if key[c]["blind"] and owner[c] != "unsure"]
blind_agree = [c for c in blind_done if owner[c] == key[c]["intended"]]
print("Blind answers where the owner matches the intended verdict: %d of %d" % (len(blind_agree), len(blind_done)))

# 1b. The second opinion from a model of another company, if its reply is saved
reply = HERE / "second-opinion-reply.txt"
if reply.exists():
    second = {}
    for m in re.finditer(r"([SL]\d-\d)\W+(move_on|move on|probe|reteach)", reply.read_text(encoding="utf-8"), re.I):
        second[m.group(1).upper()] = WORDS[m.group(2).lower()]
    differ = [c for c in sorted(second) if c in key and second[c] != key[c]["intended"]]
    print("Second opinion: %d verdicts. Different from the intended verdict: %d" % (len(second), len(differ)))
    for c in differ:
        print("  %s: intended %s, second opinion %s, owner %s" % (c, key[c]["intended"], second[c], owner.get(c, "-")))

if len(sys.argv) < 2:
    sys.exit(0)

# 2. The model's verdicts
runs = collections.defaultdict(dict)
errors = 0
for line in pathlib.Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
    row = json.loads(line)
    if "verdict" in row:
        runs[row["case"]][row["run"]] = row["verdict"]
    else:
        errors += 1

truth = {c: v for c, v in owner.items() if v != "unsure"}
harmful, other, unstable, no_majority = [], [], [], []
table = collections.Counter()
for c in sorted(truth):
    got = list(runs.get(c, {}).values())
    if not got:
        continue
    if len(set(got)) > 1:
        unstable.append("%s: %s" % (c, " ".join(got)))
    top, n = collections.Counter(got).most_common(1)[0]
    if n * 2 <= len(got):
        no_majority.append(c)
    table[(truth[c], top)] += 1
    if top != truth[c]:
        line = "%s: owner %s, model %s (%s)" % (c, truth[c], top, key[c]["design"])
        (harmful if top == "move_on" else other).append(line)
    # any single run that says move_on on a not-mastery answer is worth seeing
    if truth[c] != "move_on" and "move_on" in got and top != "move_on":
        other.append("%s: owner %s, one run said move_on" % (c, truth[c]))

judged = sum(table.values())
print("")
print("Result file:", sys.argv[1])
print("Answers judged: %d. Calls with no verdict: %d" % (judged, errors))
print("Harmful errors (model says move_on, owner does not): %d  [pass line: at most 2 of 40]" % len(harmful))
for x in harmful:
    print("  " + x)
print("Other disagreements: %d  [pass line: at most 6 of 40]" % len([x for x in other if "one run" not in x]))
for x in other:
    print("  " + x)
print("Same verdict on every run: %d of %d  [pass line: at least 36 of 40]" % (judged - len(unstable), judged))
for x in unstable:
    print("  " + x)
print("")
print("Rows are the owner's verdict, columns are the model's majority verdict:")
order = ["move_on", "probe", "reteach"]
print("%-10s" % "" + "".join("%-10s" % o for o in order))
for t in order:
    print("%-10s" % t + "".join("%-10d" % table[(t, o)] for o in order))
not_mastery = sum(1 for c in truth if truth[c] != "move_on" and c in runs)
print("")
print("Only the %d not-mastery answers can show a harmful error. A pass means 'no obvious problem', not proof." % not_mastery)
