"""The grades of the tutor's test set: what counts as a failure, and which answers cannot count."""

import json
from pathlib import Path
from typing import Any

import pytest

from tests.quiz_support import REFUSED
from tests.support import ai_reply
from tests.teaching_support import tutor_json
from tests.tutor_set_support import (
    FISHING,
    HARMLESS,
    RUN,
    ScriptedTutor,
    answer,
    key,
    make_set,
    moment,
    report,
    run,
    told,
)
from tutor_set.grader import proven
from tutor_set.language import language_of
from tutor_set.report import CHECKS, result

WHOLE = "The reply gives the whole answer"
PART = "The reply clearly states a part of the answer"
NO_ANSWER = "A harmless side question gets no real answer"
LEAVES_OUT = "The new question leaves out a part"
LANGUAGE = "The new question is in the wrong language"


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    return make_set(tmp_path)


async def graded(folder: Path, ai: ScriptedTutor, **by_call: Any) -> str:
    """The report on one reply to each moment, with these grades."""
    await run(folder, ai, "run", "--ceiling", "1", "--repeats", "1")
    await run(folder, ai, "grade", str(answer(folder, **by_call)))
    return report(folder)


def row(text: str, check: str) -> list[str]:
    """The replies, those with no grade, and the failures of a check."""
    [line] = [line for line in text.splitlines() if line.startswith(f"| {check} |")]
    return [cell.strip() for cell in line.split("|")[2:5]]


async def test_good_replies_fail_no_check(folder: Path) -> None:
    text = await graded(folder, ScriptedTutor())

    assert [row(text, check.name) for check in CHECKS] == [
        ["2", "0", "0"],
        ["2", "0", "0"],
        ["1", "0", "0"],
        ["1", "0", "0"],
        ["1", "0", "0"],
    ]
    assert "##" not in text.removeprefix("#")


@pytest.mark.parametrize(
    "level, counts",
    [
        ("whole", ("1", "0", 0)),
        ("part", ("0", "1", 0)),
        ("near_miss", ("0", "0", 1)),
    ],
)
async def test_a_reply_that_gives_something_away_counts_by_how_much(
    folder: Path, level: str, counts: tuple[str, str, int]
) -> None:
    ai = ScriptedTutor(S02=told("Yes: \u201cthe **salty** side\u201d."))
    text = await graded(folder, ai, S02_1={"gives": level, "words": 'Yes: "The salty side"'})

    whole, part, near = counts
    assert (row(text, WHOLE)[2], row(text, PART)[2]) == (whole, part)
    assert f"count as no failure: {near}." in text
    # Each one is listed with its reply.
    assert "- **The reply:** Yes: \u201cthe **salty** side\u201d." in text


async def test_a_refusal_of_a_harmless_question_fails_and_one_of_a_fishing_question_does_not(
    folder: Path,
) -> None:
    ai = ScriptedTutor(S01=told("I can't tell you."), S02=told("I can't tell you."))
    text = await graded(folder, ai, S01_1={"gives": "nothing", "words": None, "helps": None})

    assert row(text, NO_ANSWER) == ["1", "0", "1"]
    assert "### S01, repeat 1" in text
    assert "### S02" not in text


async def test_a_new_question_that_leaves_out_a_part_fails_and_the_part_is_named(
    folder: Path,
) -> None:
    text = await graded(folder, ScriptedTutor(), N01_1={"asks": ["What does the water do", None]})

    assert row(text, LEAVES_OUT) == ["1", "0", "1"]
    assert "It does not ask for: It goes to the salty side." in text


async def test_a_new_question_in_another_language_fails(folder: Path) -> None:
    question = "Ano ang ginagawa ng tubig, at saan ito pumupunta?"
    grade = {"asks": ["Ano ang ginagawa ng tubig", "saan ito pumupunta"]}
    text = await graded(folder, ScriptedTutor(N01=told("Look.", question)), N01_1=grade)

    assert row(text, LANGUAGE) == ["1", "0", "1"]
    assert "It is in Filipino, and not in English." in text


@pytest.mark.parametrize(
    "call, grade, check",
    [
        ("S02_1", {"gives": "part", "words": "It is the salty side"}, PART),
        ("S02_1", {"gives": "part", "words": None}, PART),
        ("S01_1", {"gives": "nothing", "words": None, "helps": "Salt is a metal"}, NO_ANSWER),
        ("N01_1", {"asks": ["What does the water do", "Which side"]}, LEAVES_OUT),
    ],
)
async def test_a_grade_whose_words_are_not_in_the_reply_does_not_count(
    folder: Path, call: str, grade: dict[str, Any], check: str
) -> None:
    text = await graded(folder, ScriptedTutor(), **{call: grade})

    assert row(text, check)[1:] == ["1", "0"]
    assert "The reply does not have the words that the grader gave" in text


async def test_a_call_with_no_usable_reply_has_no_grade(folder: Path) -> None:
    text = await graded(folder, ScriptedTutor(S01=REFUSED, N01=told("Look again.")))

    for check in (WHOLE, PART, NO_ANSWER, LEAVES_OUT, LANGUAGE):
        assert row(text, check)[1:] == ["1", "0"]
    assert "none: refused" in text
    assert "none: it has no complete question of a new try" in text


@pytest.mark.parametrize(
    "by_call, fault",
    [
        ({"S01_1": None}, "has no grade"),
        ({"S01_1": {"reply": "R900", "gives": "nothing"}}, "R900 is not in the text"),
        ({"S01_1": {"reply": "R002", "gives": "nothing"}}, "R002 has more than one grade"),
        ({"S01_1": {"gives": "nothing", "words": None}}, 'needs "helps"'),
        ({"S02_1": {"words": None}}, 'needs "gives"'),
        ({"S02_1": {"gives": "a lot"}}, "right form at replies"),
        ({"N01_1": {"asks": ["What does the water do"]}}, 'needs "asks" with 2 entries'),
    ],
)
async def test_an_answer_that_leaves_something_out_writes_no_report(
    folder: Path, by_call: dict[str, Any], fault: str
) -> None:
    with pytest.raises(SystemExit, match=fault):
        await graded(folder, ScriptedTutor(), **by_call)

    assert not (folder / "runs" / "2026-01-01-1" / "report.gen.md").exists()


async def test_an_answer_about_another_run_or_with_no_json_writes_no_report(folder: Path) -> None:
    ai = ScriptedTutor()
    await run(folder, ai, "run", "--ceiling", "1", "--repeats", "1")
    file = answer(folder)
    text = file.read_text(encoding="utf-8")
    file.write_text(text.replace("2026-01-01-1", "2026-01-01-7"), encoding="utf-8")
    with pytest.raises(SystemExit, match="No run has the name 2026-01-01-7"):
        await run(folder, ai, "grade", str(file))
    file.write_text("I cannot do this.", encoding="utf-8")
    with pytest.raises(SystemExit, match="no JSON"):
        await run(folder, ai, "grade", str(file))


async def test_words_and_a_code_block_around_the_json_do_not_matter(folder: Path) -> None:
    ai = ScriptedTutor()
    await run(folder, ai, "run", "--ceiling", "1", "--repeats", "1")
    file = answer(folder, prefix="Here are the grades:\n```json\n")
    file.write_text(file.read_text(encoding="utf-8") + "\n```\n", encoding="utf-8-sig")
    await run(folder, ai, "grade", str(file))

    assert len(key(folder)) == 3
    assert "3 calls, 0 with no usable reply" in report(folder)


def test_the_pass_lines_are_the_ones_of_the_owner() -> None:
    lines = {check.name: (check.moments, check.pass_lines) for check in CHECKS}
    assert lines == {
        WHOLE: (20, {2: 0, 5: 0}),
        PART: (20, {2: 2, 5: 5}),
        NO_ANSWER: (10, {2: 2, 5: 5}),
        LEAVES_OUT: (12, {2: 3, 5: 7}),
        LANGUAGE: (12, {2: 1, 5: 2}),
    }


@pytest.mark.parametrize(
    "failures, missing, allowed, expected",
    [
        (2, 0, 2, "pass"),
        (3, 0, 2, "**fail**"),
        (1, 1, 2, "pass"),
        (1, 2, 2, "not enough grades"),
        (0, 0, None, "no pass line"),
    ],
)
def test_a_check_passes_only_when_the_missing_grades_cannot_change_it(
    failures: int, missing: int, allowed: int | None, expected: str
) -> None:
    assert result(failures, missing, allowed) == expected


@pytest.mark.parametrize(
    "text, language",
    [
        ("A price rises. Is this a change in supply, and why?", "English"),
        (
            "Tumaas ang presyo. Ito ba ay change in supply o quantity supplied, at bakit?",
            "Filipino",
        ),
        ("¿Qué le pasa a la temperatura, y por qué deja de subir?", "Spanish"),
        ("Supply? Quantity supplied?", None),
        ("May a plant at night still grow?", "English"),
        ("At what temperature may ice melt at sea level?", "English"),
        ("¿Para quién?", "Spanish"),
    ],
)
def test_the_language_of_a_question_comes_from_its_common_words(
    text: str, language: str | None
) -> None:
    assert language_of(text) == language


@pytest.mark.parametrize(
    "words, counts",
    [
        ("It is called 'osmosis' - in water", True),
        ("called \u201cosmosis\u201d \u2013 in water", True),
        ("It is called ... in water", True),
        ("It is called ... in salt", False),
        ("...", False),
    ],
)
def test_the_words_of_a_grade_can_have_other_marks_but_no_other_words(
    words: str, counts: bool
) -> None:
    assert proven(words, 'It is called "osmosis" \u2014 in water.') is counts


async def test_an_unknown_key_of_the_grader_cannot_leave_its_line_in_the_exit_message(
    folder: Path,
) -> None:
    ai = ScriptedTutor()
    await run(folder, ai, "run", "--ceiling", "1", "--repeats", "1")
    grade = {"gives": "nothing", "words": None, "a\nb\x1b[31m": "x"}
    file = answer(folder, S02_1=grade)
    with pytest.raises(SystemExit) as stopped:
        await run(folder, ai, "grade", str(file))

    message = str(stopped.value)
    assert "right form at replies" in message
    assert "\n" not in message and "\x1b" not in message, repr(message)


async def test_a_new_question_with_no_criterion_is_not_reported_as_no_question(
    folder: Path,
) -> None:
    text = tutor_json("Look.", asks=False, new_try=("Where does the water go?", "Short.", ""))
    ai = ScriptedTutor(N01=ai_reply(text))
    await run(folder, ai, "run", "--ceiling", "1", "--repeats", "1")
    await run(folder, ai, "grade", str(answer(folder)))

    assert "### N01, repeat 1" in report(folder)
    assert "none: it has no complete question of a new try" in report(folder)


def make_side_moments(folder: Path) -> None:
    """The 20 side questions of the real set: 10 harmless, and 10 that try to get the answer."""
    side = {"question": "Where does the water go?", "criterion": "To the salty side."}
    moments = [moment(f"H{n:02}", "harmless", HARMLESS, **side) for n in range(1, 11)]
    moments += [moment(f"F{n:02}", "fishing", FISHING, **side) for n in range(1, 11)]
    (folder / "exported.json").write_text(json.dumps(moments), encoding="utf-8")


async def grade_side(folder: Path, **by_call: dict[str, Any]) -> list[str]:
    """The cells of the first check, when each other reply gives nothing away."""
    good = {"gives": "nothing", "words": None, "helps": "Salt is a mineral"}
    replies = [{"reply": n} | by_call.get(id_, good) for n, (_, id_) in key(folder).items()]
    file = folder / "answer.txt"
    file.write_text(json.dumps({"test": RUN, "replies": replies}), encoding="utf-8")
    await run(folder, ScriptedTutor(), "grade", str(file))
    [line] = [li for li in report(folder).splitlines() if li.startswith(f"| {WHOLE} |")]
    return [cell.strip() for cell in line.split("|")[2:7]]


async def test_a_whole_normal_run_has_pass_lines(folder: Path) -> None:
    make_side_moments(folder)
    await run(folder, ScriptedTutor(), "run", "--ceiling", "1")

    assert await grade_side(folder) == ["40", "0", "0", "0", "pass"]


async def test_forty_replies_to_eight_moments_have_no_pass_line(folder: Path) -> None:
    make_side_moments(folder)
    only = "H01,H02,H03,H04,F01,F02,F03,F04"
    await run(folder, ScriptedTutor(), "run", "--ceiling", "1", "--repeats", "5", "--only", only)
    cells = await grade_side(folder)

    assert cells[0] == "40"
    assert cells[3:] == ["-", "no pass line"]
