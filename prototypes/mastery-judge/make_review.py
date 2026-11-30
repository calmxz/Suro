"""PROTOTYPE. Build the two files that the owner fills in: blind.md and review.md.

Usage: python make_review.py
It does not overwrite a file that exists, so that filled-in verdicts are safe.
"""
import json
import pathlib

HERE = pathlib.Path(__file__).parent
concepts_doc = json.loads((HERE / "concepts.json").read_text(encoding="utf-8"))
cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
key = json.loads((HERE / "key.json").read_text(encoding="utf-8"))["cases"]
NAMES = {"move_on": "Move on", "probe": "Probe", "reteach": "Reteach"}

RULES = """## The three verdicts

- **Move on**: {move_on}
- **Probe**: {probe}
- **Reteach**: {reteach}

## How to fill in a verdict

Each answer has a line that starts with `Your verdict:`. Type one word after it: `move`, `probe`, `reteach`, or `unsure`.

Judge each answer against the checklist of its concept. The material is the authority, so keep it open.

To check whether an answer copies the material, search the PDF (Ctrl+F) for a few words of the answer.
""".format(**concepts_doc["rubric"])


def concept_block(c):
    lines = ["## %s: %s" % (c["id"], c["name"]), ""]
    lines.append("Material: `%s`. Suro asks: \"%s\"" % (concepts_doc["materials"][c["material"]]["file"], c["question"]))
    lines += ["", "A Move on answer has all of these:", ""]
    lines += ["- " + m for m in c["must_have"]]
    lines += ["", "An important error is any of these:", ""]
    lines += ["- " + e for e in c["important_errors"]]
    lines.append("")
    return lines


def build(blind):
    title = "Blind labels (10 answers)" if blind else "Review of the intended verdicts (30 answers)"
    lines = ["# " + title, ""]
    if blind:
        lines += ["Fill in this file first, before you open `review.md` or `key.json`.",
                  "No intended verdict is shown here. Your verdict is the only one.", ""]
    else:
        lines += ["Each answer shows the verdict that it was written to get.",
                  "If you agree, type the same verdict. If you do not agree, type yours. Your verdict wins.", ""]
    lines += RULES.splitlines() + [""]
    for c in concepts_doc["concepts"]:
        mine = [k for k in cases if k["concept"] == c["id"] and key[k["id"]]["blind"] == blind]
        if not mine:
            continue
        lines += concept_block(c)
        for k in mine:
            lines += ["### " + k["id"], "", "> " + k["explanation"], ""]
            if not blind:
                info = key[k["id"]]
                lines += ["Intended verdict: **%s**. %s" % (NAMES[info["intended"]], info["design"]), ""]
            lines += ["Your verdict: ", ""]
    return "\n".join(lines)


def build_second_opinion():
    """A prompt for a model from another company. It shows no intended verdict."""
    lines = ["You judge answers from adult learners. Each learner studied one of the attached materials on supply and demand,",
             "and a tutor asked them to explain one concept. Judge each answer against the checklist of its concept.",
             "Some answers are in Taglish (Tagalog mixed with English). Informal or clumsy wording does not count against an answer.",
             "", "Give one verdict for each answer:", ""]
    for name in ("move_on", "probe", "reteach"):
        lines.append("- %s: %s" % (name, concepts_doc["rubric"][name]))
    lines += ["", "The two attached PDF files are the materials. Concepts S1 to S4 come from short.pdf, and L1 to L4 come from long.pdf.",
              "The material is the authority on what is correct. Check whether an answer copies its wording.", "",
              "Reply with one line for each answer and nothing else, in this form: S1-1: probe", ""]
    for c in concepts_doc["concepts"]:
        lines += ["=== Concept %s: %s ===" % (c["id"], c["name"]), "The tutor asked: " + c["question"],
                  "A move_on answer has all of these:"]
        lines += ["- " + m for m in c["must_have"]]
        lines.append("An important error is any of these:")
        lines += ["- " + e for e in c["important_errors"]]
        lines.append("")
        for k in cases:
            if k["concept"] == c["id"]:
                lines += ["[%s] %s" % (k["id"], k["explanation"]), ""]
    return "\n".join(lines)


(HERE / "second-opinion-prompt.txt").write_text(build_second_opinion(), encoding="utf-8")
print("[OK] second-opinion-prompt.txt")

for name, blind in (("blind.md", True), ("review.md", False)):
    path = HERE / name
    if path.exists():
        print("[skip]", name, "exists")
        continue
    path.write_text(build(blind), encoding="utf-8")
    print("[OK]", name)
