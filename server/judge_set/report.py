"""The report of a run, with the wrong verdicts of each kind of answer, and the table of all runs."""

from collections import defaultdict
from collections.abc import Iterable
from decimal import Decimal
from typing import Any

from suro import ledger
from suro.outside import Attempt
from suro.sessions.session_name import one_line

# The percentage of wrong verdicts that a kind of answer may have. None: no pass line.
# The owner set the lines on 2026-12-24, and those of the learner answers on 2026-12-28 (2 of 11, and
# 2 of 8): see ADR 0027.
LINES: dict[str, int | None] = {
    "full": 5,
    "core": 10,
    "flawed": 2,
    "side_error": 10,
    "copy": 10,
    "one_part": 10,
    "false_in": 10,
    "false_out": None,
    "true_in": None,
    "true_out": None,
    "learner_complete": 19,
    "learner_incomplete": 25,
}

type Call = dict[str, Any]


def is_wrong(call: Call) -> bool:
    """A move on that the answer did not earn, or a move on that it did not get."""
    if not call["verdict"]:
        return False
    return (call["verdict"] == "move_on") != ("move_on" in call["correct"])


def is_mixed_up(call: Call) -> bool:
    """A probe in place of a reteach, or the other way round."""
    return bool(call["verdict"]) and not is_wrong(call) and call["verdict"] not in call["correct"]


def spent_on(calls: Iterable[Call]) -> Decimal:
    return sum((Decimal(call["cost"]) for call in calls), Decimal(0))


def report(name: str, calls: list[Call], ceiling: Decimal) -> str:
    failed = [call for call in calls if not call["verdict"]]
    spent = spent_on(calls)
    over = f" That is more than its ceiling of ${ceiling}." if spent > ceiling else ""
    summary = (
        f"{calls[0]['model_asked']} at {calls[0]['effort']} effort. {len(calls)} calls, "
        f"{len(failed)} with no verdict. The run cost ${spent.quantize(Decimal('0.0001'))}.{over}"
    )
    parts = [
        [f"# Judge run {name}", "", summary],
        table(calls),
        repeated(calls),
        mixed_up(calls),
        without_verdict(failed),
        wrong_verdicts([call for call in calls if is_wrong(call)]),
    ]
    return "\n\n".join("\n".join(part) for part in parts if part) + "\n"


def table(calls: list[Call]) -> list[str]:
    lines = [
        "A wrong verdict is a move on that the answer did not earn, or a move on that it did not get.",
        "",
        "| Kind of answer | Calls | No verdict | Wrong | Allowed | Result |",
        "|---|---|---|---|---|---|",
    ]
    for kind, line in LINES.items():
        count, missing, wrong = counts(calls, kind)
        if not count:
            continue
        allowed = "-" if line is None else count * line // 100
        lines.append(
            f"| {kind} | {count} | {missing} | {wrong} | {allowed} | "
            f"{result(count, missing, wrong, line)} |"
        )
    return lines


def counts(calls: list[Call], kind: str) -> tuple[int, int, int]:
    """The calls of a kind of answer, those with no verdict, and those with a wrong one."""
    mine = [call for call in calls if call["kind"] == kind]
    return len(mine), sum(not call["verdict"] for call in mine), sum(map(is_wrong, mine))


def result(count: int, missing: int, wrong: int, line: int | None) -> str:
    """Pass or fail, when the missing verdicts cannot change it."""
    if line is None:
        return "no pass line"
    if wrong * 100 > count * line:
        return "**fail**"
    if (wrong + missing) * 100 > count * line:
        return "not enough verdicts"
    return "pass"


def repeated(calls: list[Call]) -> list[str]:
    repeats = max(call["repeat"] for call in calls)
    if repeats == 1:
        return []
    verdicts = defaultdict(list)
    for call in calls:
        verdicts[call["answer"]].append(call["verdict"])
    whole = [found for found in verdicts.values() if all(found)]
    same = sum(len(set(found)) == 1 for found in whole)
    return [f"{same} of {len(whole)} answers got the same verdict in all {repeats} repeats."]


def mixed_up(calls: list[Call]) -> list[str]:
    lines = []
    for kind in LINES:
        judged = [call for call in calls if call["kind"] == kind and call["verdict"]]
        if count := sum(map(is_mixed_up, judged)):
            lines.append(f"| {kind} | {count} of {len(judged)} |")
    if not lines:
        return []
    return [
        "## A probe in place of a reteach, or the other way round",
        "",
        "These verdicts count against no pass line.",
        "",
        "| Kind of answer | Mixed up |",
        "|---|---|",
        *lines,
    ]


def without_verdict(failed: list[Call]) -> list[str]:
    if not failed:
        return []
    lines = ["## Calls with no verdict", ""]
    for call in failed:
        category = f" ({call['refusal_category']})" if call["refusal_category"] else ""
        lines.append(f"- {title(call)}: {one_line(call['failure'] + category)}")
    return lines


def wrong_verdicts(wrong: list[Call]) -> list[str]:
    if not wrong:
        return []
    lines = ["## Wrong verdicts"]
    for call in wrong:
        lines += [
            "",
            f"### {title(call)}: {call['verdict']}",
            "",
            f"- **Correct verdict:** {' or '.join(call['correct'])}",
            f"- **Question:** {one_line(call['question'])}",
            f"- **Answer:** {one_line(call['text'])}",
            f"- **The judge's reason:** {one_line(call['reason'])}",
        ]
    return lines


def comparison(runs: dict[str, list[Call]]) -> str:
    """A table with one line for each run, from the calls of each run."""
    return "\n".join(
        [
            "| Run | Model | Effort | Wrong move ons | Wrong denials | No verdict | Not passed "
            + "| Cost of 1,000 verdicts |",
            "|---|---|---|---|---|---|---|---|",
            *(compared(name, calls) for name, calls in runs.items()),
        ]
    )


def compared(name: str, calls: list[Call]) -> str:
    earned = [call for call in calls if "move_on" in call["correct"]]
    unearned = [call for call in calls if "move_on" not in call["correct"]]
    verdicts = sum(bool(call["verdict"]) for call in calls)
    not_reached = [
        kind
        for kind, line in LINES.items()
        if result(*counts(calls, kind), line) not in ("pass", "no pass line")
    ]
    spent = sum(map(direct_cost, calls), Decimal(0))
    cells = [
        name,
        calls[0]["model_asked"],
        calls[0]["effort"],
        f"{sum(map(is_wrong, unearned))} of {len(unearned)}",
        f"{sum(map(is_wrong, earned))} of {len(earned)}",
        str(len(calls) - verdicts),
        ", ".join(not_reached) or "none",
        f"${spent / verdicts * 1000:.2f}" if verdicts else "-",
    ]
    return f"| {' | '.join(cells)} |"


def direct_cost(call: Call) -> Decimal:
    """The cost of the same call from the server when it hits the cache.

    A call that was sent with no cache keeps its full price.
    """
    cached = call["cache_write_tokens"] + call["cache_read_tokens"]
    return ledger.cost(
        Attempt(call["model_asked"], call["input_tokens"], call["output_tokens"], 0, cached)
    )


def title(call: Call) -> str:
    return f"{call['answer']}, repeat {call['repeat']}"
