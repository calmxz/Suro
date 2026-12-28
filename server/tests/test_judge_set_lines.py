"""The real test set of the judge, and the pass line of each kind of answer."""

from decimal import Decimal
from pathlib import Path
from typing import get_args

import pytest

from judge_set import __main__ as command
from judge_set.answers import SET_FOLDER, load
from judge_set.report import LINES, report
from suro.judge import judge


def test_the_real_set_is_whole() -> None:
    answers = load(SET_FOLDER)

    assert len({answer.id for answer in answers}) == len(answers) == 370
    assert {answer.kind for answer in answers} == set(LINES)
    for file in (SET_FOLDER / "pages").rglob("*.txt"):
        assert file.read_text(encoding="utf-8").strip(), file
    for answer in answers:
        assert answer.to_judge.passage.startswith("[page "), answer.id
        assert answer.correct and set(answer.correct) <= set(get_args(judge.Verdict)), answer.id
        right = {"full", "core", "true_in", "true_out", "learner_complete"}
        assert ("move_on" in answer.correct) == (answer.kind in right), answer.id


def test_each_id_of_the_real_set_fits_in_a_batch() -> None:
    answers = load(SET_FOLDER)

    # Anthropic refuses a batch with an ID of more than 64 characters.
    run = Path("2026-12-28-10")
    assert max(len(command.item_id(run, command.call_id(a, 1))) for a in answers) <= 64


@pytest.mark.parametrize(
    "kind, count, wrong, missing, result",
    [
        ("full", 42, 2, 0, "pass"),
        ("full", 42, 3, 0, "**fail**"),
        ("flawed", 42, 0, 0, "pass"),
        ("flawed", 42, 1, 0, "**fail**"),
        ("core", 42, 4, 0, "pass"),
        ("core", 42, 5, 0, "**fail**"),
        ("core", 42, 3, 1, "pass"),
        ("core", 42, 0, 41, "not enough verdicts"),
        ("core", 42, 5, 37, "**fail**"),
        ("true_in", 27, 20, 0, "no pass line"),
        ("learner_complete", 11, 2, 0, "pass"),
        ("learner_complete", 11, 3, 0, "**fail**"),
        ("learner_incomplete", 8, 2, 0, "pass"),
        ("learner_incomplete", 8, 3, 0, "**fail**"),
    ],
)
def test_a_kind_passes_only_when_the_missing_verdicts_cannot_change_it(
    kind: str, count: int, wrong: int, missing: int, result: str
) -> None:
    denied = kind in ("flawed", "learner_incomplete")
    good = "reteach" if denied else "move_on"
    bad = "move_on" if denied else "probe"
    verdicts = [bad] * wrong + [None] * missing + [good] * (count - wrong - missing)
    found = [
        {
            "id": f"a{n}_1",
            "answer": f"a{n}",
            "repeat": 1,
            "kind": kind,
            "correct": [good],
            "question": "Q?",
            "text": "A.",
            "verdict": value,
            "reason": "R.",
            "failure": None if value else "expired",
            "refusal_category": None,
            "model_asked": "m",
            "effort": "high",
            "cost": "0",
        }
        for n, value in enumerate(verdicts)
    ]

    [row] = [x for x in report("r", found, Decimal(1)).splitlines() if x.startswith("| " + kind)]
    assert row.endswith(f"| {result} |")
