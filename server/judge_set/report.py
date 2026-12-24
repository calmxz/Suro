"""The report of a run: the wrong verdicts of each kind of answer, next to its pass line."""

from collections import defaultdict
from decimal import Decimal
from typing import Any

from judge_set.answers import SetAnswer

# The percentage of wrong verdicts that a kind of answer may have. None: no pass line.
# The owner set the lines on 2026-12-24, in #52.
LINES: dict[str, int | None] = {
    "full": 5,
    "core": 10,
    "flawed": 2,
    "side_error": 10,
    "repeat": 10,
    "one_part": 10,
    "false_in": 10,
    "false_out": None,
    "true_in": None,
    "true_out": None,
}

type Call = dict[str, Any]


def is_wrong(call: Call) -> bool:
    """A move on that the answer did not earn, or a move on that it did not get."""
    return (call["verdict"] == "move_on") != ("move_on" in call["correct"])


def report(name: str, calls: list[Call], answers: list[SetAnswer], repeats: int) -> str:
    judged = [call for call in calls if call["verdict"]]
    failed = [call for call in calls if not call["verdict"]]
    wrong = [call for call in judged if is_wrong(call)]
    mixed = [c for c in judged if not is_wrong(c) and c["verdict"] not in c["correct"]]
    spent = sum((Decimal(call["cost"]) for call in calls), Decimal(0))
    lines = [
        f"# Judge run {name}",
        "",
        (
            f"{calls[0]['model_asked']} at {calls[0]['effort']} effort. {len(calls)} calls, "
            f"{len(failed)} with no verdict. The run cost ${spent.quantize(Decimal('0.0001'))}."
        ),
        "",
        (
            "A wrong verdict is a move on that the answer did not earn, or a move on that it did not "
            "get."
        ),
        "",
        "| Kind of answer | Verdicts | Wrong | Allowed | Result |",
        "|---|---|---|---|---|",
    ]
    for kind, line in LINES.items():
        if not any(call["kind"] == kind for call in calls):
            continue
        count = sum(call["kind"] == kind for call in judged)
        errors = sum(call["kind"] == kind for call in wrong)
        allowed = "-" if line is None else count * line // 100
        if not count:
            result = "no verdict"
        elif line is None:
            result = "no pass line"
        else:
            result = "pass" if errors * 100 <= count * line else "**fail**"
        lines.append(f"| {kind} | {count} | {errors} | {allowed} | {result} |")
    if repeats > 1:
        lines += ["", stable(judged, repeats)]
    if mixed:
        lines += [
            "",
            "## A probe in place of a reteach, or the other way round",
            "",
            "These verdicts count against no pass line.",
            "",
            "| Kind of answer | Mixed up |",
            "|---|---|",
        ]
        for kind in LINES:
            count = sum(call["kind"] == kind for call in judged)
            if errors := sum(call["kind"] == kind for call in mixed):
                lines.append(f"| {kind} | {errors} of {count} |")
    if failed:
        lines += ["", "## Calls with no verdict", ""]
        for call in failed:
            category = f" ({call['refusal_category']})" if call["refusal_category"] else ""
            lines.append(f"- {call['answer']}: {call['failure']}{category}")
    if wrong:
        lines += ["", "## Wrong verdicts"]
        texts = {answer.id: answer.to_judge for answer in answers}
        for call in wrong:
            read = texts[call["answer"]]
            lines += [
                "",
                f"### {call['answer']}: {call['verdict']}",
                "",
                f"- **Question:** {one_line(read.question)}",
                f"- **Answer:** {one_line(read.answer)}",
                f"- **The judge's reason:** {one_line(call['reason'])}",
            ]
    return "\n".join(lines) + "\n"


def stable(judged: list[Call], repeats: int) -> str:
    verdicts = defaultdict(list)
    for call in judged:
        verdicts[call["answer"]].append(call["verdict"])
    whole = [found for found in verdicts.values() if len(found) == repeats]
    same = sum(len(set(found)) == 1 for found in whole)
    return f"{same} of {len(whole)} answers got the same verdict in all {repeats} repeats."


def one_line(text: str) -> str:
    """Text of a model stays in its line."""
    return " ".join("".join(c if c.isprintable() else " " for c in text).split())
