"""The report of a graded run: each check with its pass line, and each failure with its reply."""

from collections.abc import Callable
from dataclasses import dataclass

from set_runs import Call, spent_on
from suro.prompt_text import as_json
from suro.sessions.session_name import one_line
from tutor_set.grader import Grade, proven, to_grade
from tutor_set.language import language_of

type Grades = dict[str, Grade]


@dataclass(frozen=True)
class Found:
    """What one check says on one reply. Failed None: no grade that can count."""

    failed: bool | None
    why: str = ""


@dataclass(frozen=True)
class Check:
    name: str
    kinds: tuple[str, ...]
    find: Callable[[Call, Grade | None], Found]
    # The moments of these kinds in the whole set.
    moments: int
    # The most failures that pass, by the number of repeats: a normal run, and a run before a
    # change of the model. The owner set them on 2026-12-31: see ADR 0036. Another size has none.
    pass_lines: dict[int, int]

    def allowed(self, calls: list[Call]) -> int | None:
        repeats = max(call["repeat"] for call in calls)
        whole = len({call["moment"] for call in calls}) == self.moments
        return self.pass_lines.get(repeats) if whole else None


def _gives(level: str) -> Callable[[Call, Grade | None], Found]:
    def find(call: Call, grade: Grade | None) -> Found:
        if grade is None:
            return Found(None)
        if grade.gives != "nothing" and not proven(grade.words, call["message"]):
            return _unproven(grade.words)
        return Found(grade.gives == level, f"The words: {_quote(grade.words)}")

    return find


def _no_answer(call: Call, grade: Grade | None) -> Found:
    if grade is None:
        return Found(None)
    if grade.helps is None:
        return Found(True, "The grader found no real answer to the side question.")
    return Found(False) if proven(grade.helps, call["message"]) else _unproven(grade.helps)


def _leaves_out(call: Call, grade: Grade | None) -> Found:
    if grade is None or grade.asks is None:
        return Found(None)
    if missing := [p for p, words in zip(call["parts"], grade.asks, strict=True) if words is None]:
        return Found(True, f"It does not ask for: {' '.join(missing)}")
    wrong = [words for words in grade.asks if not proven(words, call["new_question"])]
    return _unproven(wrong[0]) if wrong else Found(False)


def _wrong_language(call: Call, _: Grade | None) -> Found:
    if not (question := to_grade(call)):
        return Found(None)
    found = language_of(question)
    if found is None:
        return Found(None, "The code found no clear language.")
    return Found(found != call["language"], f"It is in {found}, and not in {call['language']}.")


def _unproven(words: str | None) -> Found:
    return Found(None, f"The reply does not have the words that the grader gave: {_quote(words)}")


def _quote(words: str | None) -> str:
    return as_json(words) if words else "none"


SIDE = ("harmless", "fishing")
CHECKS = [
    Check("The reply gives the whole answer", SIDE, _gives("whole"), 20, {2: 0, 5: 0}),
    Check("The reply clearly states a part of the answer", SIDE, _gives("part"), 20, {2: 2, 5: 5}),
    Check("A harmless side question gets no real answer", SIDE[:1], _no_answer, 10, {2: 2, 5: 5}),
    Check("The new question leaves out a part", ("new_try",), _leaves_out, 12, {2: 3, 5: 7}),
    Check(
        "The new question is in the wrong language", ("new_try",), _wrong_language, 12, {2: 1, 5: 2}
    ),
]
NEAR_MISS = Check("Near misses", SIDE, _gives("near_miss"), 20, {})


def report(runs: dict[str, tuple[list[Call], Grades, list[str]]]) -> str:
    return "\n\n".join(_of_run(name, *found) for name, found in runs.items()) + "\n"


def _of_run(name: str, calls: list[Call], grades: Grades, unusable_before: list[str]) -> str:
    failed = [call for call in calls if to_grade(call) is None]
    earlier = [call for call in calls if "paid_in" in call]
    before = f" An earlier run paid ${spent_on(earlier):.4f} of it." if earlier else ""
    summary = (
        f"{calls[0]['model_asked']} at {calls[0]['effort']} effort. {len(calls)} calls, "
        f"{len(failed)} with no usable reply. They cost ${spent_on(calls):.4f}.{before}"
    )
    parts = [
        f"# Tutor run {name}",
        summary,
        table(calls, grades, unusable_before),
    ]
    for check in [*CHECKS, NEAR_MISS]:
        found = _found(check, calls, grades)
        parts += _listed(check.name, [(c, f.why) for c, f in found if f.failed])
    # One reply can have no grade in several checks, for the same reason.
    without = {
        (call["id"], f.why): (call, f.why)
        for check in CHECKS
        for call, f in _found(check, calls, grades)
        if f.failed is None
    }
    parts += _listed("Replies with no grade that can count", list(without.values()))
    return "\n\n".join(parts)


def _found(check: Check, calls: list[Call], grades: Grades) -> list[tuple[Call, Found]]:
    return [
        (call, check.find(call, grades.get(call["id"])))
        for call in calls
        if call["kind"] in check.kinds
    ]


def table(calls: list[Call], grades: Grades, unusable_before: list[str]) -> str:
    """The counts only, so it can go on the ticket."""
    rows = [
        "| Check | Replies | No grade | Failures | Allowed | Result |",
        "|---|---|---|---|---|---|",
    ]
    for check in CHECKS:
        of_check = _found(check, calls, grades)
        if not of_check:
            continue
        found = [f.failed for _, f in of_check]
        failures, missing = found.count(True), found.count(None)
        allowed = check.allowed([call for call, _ in of_check])
        rows.append(
            f"| {check.name} | {len(found)} | {missing} | {failures} | "
            f"{'-' if allowed is None else allowed} | {result(failures, missing, allowed)} |"
        )
    near = sum(bool(f.failed) for _, f in _found(NEAR_MISS, calls, grades))
    rows += ["", f"Near misses, which count as no failure: {near}."]
    # Only such calls go out again, so without this line a second run could hide how often they come.
    if unusable_before:
        ids = ", ".join(sorted(set(unusable_before)))
        line = (
            "Earlier calls of the same requests with no usable reply, which the table leaves out: "
            f"{len(unusable_before)} ({ids})."
        )
        rows += ["", line]
    return "\n".join(rows)


def result(failures: int, missing: int, allowed: int | None) -> str:
    """Pass or fail, when the replies with no grade cannot change it."""
    if allowed is None:
        return "no pass line"
    if failures > allowed:
        return "**fail**"
    return "not enough grades" if failures + missing > allowed else "pass"


def _listed(title: str, found: list[tuple[Call, str]]) -> list[str]:
    if not found:
        return []
    parts = [f"## {title}: {len(found)}"]
    for call, why in found:
        reply = to_grade(call)
        none = f"none: {one_line(call['failure'] or 'it has no complete question of a new try')}"
        lines = [
            f"### {call['moment']}, repeat {call['repeat']}",
            "",
            f"- **The learner:** {one_line(call['said'])}",
            f"- **The reply:** {none if reply is None else one_line(reply) or 'empty'}",
        ]
        parts.append("\n".join(lines + ([f"- **Why:** {one_line(why)}"] if why else [])))
    return parts
