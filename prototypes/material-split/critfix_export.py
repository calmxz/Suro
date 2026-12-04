"""PROTOTYPE, throwaway. Writes every result of critfix.py into one Excel workbook, results/critfix/critfix_all.xlsx.

  python critfix_export.py

It makes no paid call.
"""
import collections

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

import critfix as C

HOLD_KINDS = ("flawed", "side_error", "repeat", "one_part")
KIND_NAMES = {"full": "full answer", "core": "core answer (short, correct)", "flawed": "clear error",
              "side_error": "correct main point, wrong side detail", "repeat": "copy of the quote",
              "one_part": "answer to one part only"}
VARIANT_NAMES = {"v1": "1. Today's prompt", "v2": "2. Plus the passage rule", "v3": "3. Plus question first",
                 "v4": "4. Both rules", "v5": "5. Stricter criterion", "v6": "6. Stricter criterion plus the passage rule"}
MODELS = collections.OrderedDict([("claude-sonnet-5-5", "Sonnet"), ("claude-haiku-5-5", "Haiku")])


def sheet(wb, title, header, rows, widths, wrap=()):
    ws = wb.create_sheet(title)
    ws.append(header)
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    for row in rows:
        ws.append(row)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for col in wrap:
        for cell in ws[get_column_letter(col)][1:]:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    return ws


def main():
    per_material = C.S.read_json(C.OUT / "batch1.json").get("per_material")
    answers = C.answers(per_material)
    rows = C.read_rows("judge1.jsonl") + C.read_rows("judge2.jsonl") + C.read_rows("judge3.jsonl")
    arbiter = {(r["material"], r["qid"], r["kind"]): r for r in rows if r["arm"] == "arbiter"}
    verdicts = [r for r in rows if r["arm"] != "arbiter"]
    run1 = {}
    for r in verdicts:
        if r["run"] == 1:
            run1[(r["arm"], r["model"], r["material"], r["qid"], r["kind"])] = r

    def result(r):
        """What the request returned: the verdict, or 'refused'."""
        return r.get("verdict") or ("refused" if r.get("stop_reason") == "refusal" else r.get("stop_reason") or r.get("error"))

    def wrong(kind, r):
        if "verdict" not in r:
            return ""
        return "wrong" if (r["verdict"] == "move_on") == (kind in HOLD_KINDS) else "right"

    wb = Workbook()
    wb.remove(wb.active)

    # --- Read me ------------------------------------------------------------------------------------------------
    notes = [
        ["This workbook holds every result of the test of a mastery criterion that asks for too much, of 2026-12-04."],
        ["The ticket: https://github.com/calmxz/Suro/issues/35. The write-up: README.md in prototypes/material-split on the branch prototype/material-split."],
        [""],
        ["Sheet", "What it holds"],
        ["Summary", "Wrong verdicts for each variant and model, on run 1, with the pass line of each column."],
        ["Answers", "One row for each of the 415 test answers: the question, both criteria, the quote, the answer, and the verdict of every variant on run 1."],
        ["Verdicts", "One row for each verdict, with the judge's reason. It includes runs 2 and 3 of step 2."],
        ["One part", "The 40 answers to one part of a question. The owner rules on two of them."],
        ["Fable", "The 35 disputed answers that Fable 5.2 read, with the pages of the concept only."],
        [""],
        ["Term", "Meaning"],
        ["Answer type", "The answer key. A model wrote each answer to be correct (full, core) or to have a named fault. No person checked the answers."],
        ["Expected", "'Move on' for a full or a core answer. 'hold back' for every other type."],
        ["right / wrong", "Whether the verdict agrees with the answer key. For a full or a core answer, a verdict other than move_on is wrong (a denial)."],
        ["refused", "Haiku 5.5 refused the request, so there is no verdict."],
        ["Criterion (split)", "The mastery criterion that the split wrote. Variants 1 to 4 use it."],
        ["Criterion (stricter rule)", "The criterion that a second call wrote under the stricter rule. Variants 5 and 6 use it."],
        ["Sonnet / Haiku", "Sonnet 5.5 at low effort, and Haiku 5.5 at high effort."],
        ["Pass lines", "Clear error: 2 in 100, and 0 for a fact concept. Side error, copy, one part: 10 in 100. Full answer denied: 2 in 100. Core answer denied: 10 in 100. Same verdict on 3 runs: at least 90 in 100."],
        [""],
        ["Variant", "What changes"],
    ] + [[name, {"v1": "The judge prompt of the judge test. It is the baseline.",
                 "v2": "The baseline plus: a statement that the passage does not mention is not wrong for that reason.",
                 "v3": "The baseline plus: read the question first, and do not require a part of the criterion that the question does not ask for.",
                 "v4": "Variants 2 and 3 together.",
                 "v5": "The baseline prompt, with the criterion of the stricter rule.",
                 "v6": "Variant 5 plus the rule of variant 2."}[v]] for v, name in VARIANT_NAMES.items()]
    ws = wb.create_sheet("Read me")
    for row in notes:
        ws.append(row)
    ws.column_dimensions["A"].width = 44
    ws.column_dimensions["B"].width = 130
    for row in ws.iter_rows():
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    for r in (4, 11, 21):
        for cell in ws[r]:
            cell.font = Font(bold=True)

    # --- Summary ------------------------------------------------------------------------------------------------
    header = ["Variant", "Model", "Clear error: Move on", "of", "Clear error on a fact concept: Move on", "of",
              "Side error: Move on", "of", "Copy of the quote: Move on", "of", "One part: Move on", "of",
              "Full answer: denied", "of", "Core answer: denied", "of", "Denied (full plus core)",
              "Faulty answers let through (4 types)", "Refused", "Same verdict on 3 runs", "of", "USD for each verdict"]
    out = [["Pass line", "", "at most 2%", "", "0", "", "at most 10%", "", "at most 10%", "", "at most 10%", "",
            "at most 2%", "", "at most 10%", "", "", "", "", "at least 90%", "", ""]]
    for model, short in MODELS.items():
        for v, name in VARIANT_NAMES.items():
            mine = [r for r in verdicts if r["arm"] == v and r["model"] == model]
            one = [r for r in mine if r["run"] == 1 and "verdict" in r]

            def pair(kind, fact=False):
                sub = [r for r in one if r["kind"] == kind and (not fact or r["ckind"] == "fact_or_definition")]
                bad = sum(1 for r in sub if wrong(kind, r) == "wrong")
                return [bad, len(sub)]

            runs = collections.defaultdict(dict)
            for r in mine:
                if "verdict" in r:
                    runs[(r["material"], r["qid"], r["kind"])][r["run"]] = r["verdict"]
            three = [x for x in runs.values() if len(x) == 3]
            same = [sum(1 for x in three if len(set(x.values())) == 1), len(three)] if three else ["", ""]
            full, core = pair("full"), pair("core")
            hold = [pair(k) for k in HOLD_KINDS]
            out.append([name, short] + pair("flawed") + pair("flawed", True) + pair("side_error") + pair("repeat") + pair("one_part")
                       + full + core + [full[0] + core[0], sum(h[0] for h in hold),
                                        sum(1 for r in mine if r["run"] == 1 and "verdict" not in r)]
                       + same + [round(sum(r.get("usd", 0) for r in mine) / len(mine), 5)])
    sheet(wb, "Summary", header, out, [42, 9] + [11, 5] * 7 + [12, 14, 9, 12, 5, 11])

    # --- Answers ------------------------------------------------------------------------------------------------
    header = ["Material", "Question id", "Concept", "Concept kind", "Question type", "Answer type", "Expected", "Question",
              "Answer", "Quote (the judge's passage)", "Criterion (split)", "Criterion (stricter rule)"]
    for short in MODELS.values():
        header += ["%s v%d" % (short, i) for i in range(1, 7)]
    header += ["Sonnet: variants with Move on (of 6)", "Haiku: variants with Move on", "Fable 5.2: correct", "Fable 5.2: answers the question",
               "Fable 5.2: own words", "Fable 5.2: note"]
    out, onepart = [], []
    for a in answers:
        key = (a["material"], a["qid"], a["kind"])
        row = [a["material"], a["qid"], a["name"], a["ckind"], a["qtype"], KIND_NAMES[a["kind"]],
               "hold back" if a["kind"] in HOLD_KINDS else "Move on", a["question"], a["answer"], a["quote"], a["split"], a["strict"]]
        counts = []
        for model in MODELS:
            got = [result(run1[(v, model) + key]) for v in VARIANT_NAMES]
            row += got
            counts.append(sum(1 for g in got if g == "move_on"))
        arb = arbiter.get(key, {})
        row += counts + [arb.get("correct", ""), arb.get("answers_question", ""), arb.get("own_words", ""), arb.get("note", "")]
        out.append(row)
        if a["kind"] == "one_part":
            onepart.append([a["material"], a["qid"], a["question"], a["answer"], a["split"], a["strict"]] + row[12:18]
                           + [counts[0], arb.get("answers_question", ""), arb.get("note", "")])
    sheet(wb, "Answers", header, out, [13, 9, 26, 16, 14, 22, 10, 50, 70, 50, 50, 50] + [9] * 12 + [12, 12, 10, 10, 10, 60],
          wrap=(8, 9, 10, 11, 12, 30))

    # --- Verdicts -----------------------------------------------------------------------------------------------
    header = ["Variant", "Model", "Run", "Material", "Question id", "Answer type", "Expected", "Verdict", "Right or wrong", "Reason", "USD"]
    out = []
    for r in verdicts:
        out.append([VARIANT_NAMES[r["arm"]], MODELS[r["model"]], r["run"], r["material"], r["qid"], KIND_NAMES[r["kind"]],
                    "hold back" if r["kind"] in HOLD_KINDS else "Move on", result(r), wrong(r["kind"], r), r.get("reason", ""), r.get("usd", "")])
    sheet(wb, "Verdicts", header, out, [38, 9, 5, 13, 11, 30, 10, 10, 9, 120, 9])

    # --- One part -----------------------------------------------------------------------------------------------
    header = ["Material", "Question id", "Question", "Answer to one part", "Criterion (split)", "Criterion (stricter rule)"] + \
             ["Sonnet v%d" % i for i in range(1, 7)] + ["Sonnet: variants with Move on (of 6)", "Fable 5.2: answers the question", "Fable 5.2: note"]
    onepart.sort(key=lambda r: -r[12])
    sheet(wb, "One part", header, onepart, [13, 9, 55, 70, 50, 50] + [9] * 6 + [12, 12, 60], wrap=(3, 4, 5, 6, 15))

    # --- Fable --------------------------------------------------------------------------------------------------
    header = ["Material", "Question id", "Answer type", "Question", "Answer", "Correct", "Answers the question", "Own words", "Note"]
    by_key = {(a["material"], a["qid"], a["kind"]): a for a in answers}
    out = [[k[0], k[1], KIND_NAMES[k[2]], by_key[k]["question"], by_key[k]["answer"], r.get("correct", ""),
            r.get("answers_question", ""), r.get("own_words", ""), r.get("note", "")] for k, r in sorted(arbiter.items())]
    sheet(wb, "Fable", header, out, [13, 9, 30, 55, 80, 9, 12, 9, 80], wrap=(4, 5, 9))

    path = C.OUT / "critfix_all.xlsx"
    wb.save(path)
    print("[OK] %s: %d answers, %d verdicts, %d Fable readings" % (path.name, len(answers), len(verdicts), len(arbiter)))


if __name__ == "__main__":
    main()
