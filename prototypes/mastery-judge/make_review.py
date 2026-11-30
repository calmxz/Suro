"""PROTOTYPE. Build the prompt for the second opinion: second-opinion-prompt.txt.

Usage: python make_review.py
The prompt goes to a model of another company, with both PDF files attached.
It shows no intended verdict.
"""
import json
import pathlib

HERE = pathlib.Path(__file__).parent
concepts_doc = json.loads((HERE / "concepts.json").read_text(encoding="utf-8"))
cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))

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

(HERE / "second-opinion-prompt.txt").write_text("\n".join(lines), encoding="utf-8")
print("[OK] second-opinion-prompt.txt")
