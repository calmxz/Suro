import httpx
import pytest
from sqlalchemy import select

from suro.database import Database
from suro.judge.judge import Verdict
from suro.judge.mastery import concept_state, record_verdict
from suro.models import Concept, MasteryRecord, QuizQuestion
from tests.quiz_support import answer, in_quiz, judged, saved_answers, settled
from tests.support import ScriptedAi


@pytest.mark.parametrize(
    ("verdicts", "state"),
    [
        ([None], None),
        ([None, None], None),
        (["move_on"], "mastery"),
        (["probe"], "gap"),
        (["reteach", None], "gap"),
        (["move_on", "move_on"], "mastery"),
    ],
)
def test_the_first_verdicts_make_a_concept_that_was_not_checked_a_gap_or_at_mastery(
    verdicts: list[Verdict | None], state: str | None
) -> None:
    assert concept_state(verdicts) == state


@pytest.mark.parametrize("other", [None, "probe", "reteach"])
def test_one_move_on_of_two_questions_is_a_gap(other: Verdict | None) -> None:
    assert concept_state(["move_on", other]) == "gap"
    assert concept_state([other, "move_on"]) == "gap"


async def judge_c2(
    client: httpx.AsyncClient, database: Database, ai: ScriptedAi, second: Verdict
) -> tuple[int, int]:
    """Judges the two answers on the concept C2: a move on, then this verdict.

    The id of the second answer, and the id of its question.
    """
    ai.scripts["judge"] = [judged(), judged(), judged(second)]
    material_id = await in_quiz(client, ai)
    for text in ("On C1.", "On C2.", "Again on C2."):
        await answer(client, material_id, text)
        await settled(client, material_id)
    last = (await saved_answers(database))[2]
    assert last.quiz_question_id is not None
    return last.id, last.quiz_question_id


async def later(database: Database, answer_id: int, question_id: int, verdict: Verdict, tries: int):
    async with database.transaction() as db:
        question = await db.get_one(QuizQuestion, question_id)
        await record_verdict(db, question.concept_id, [question.id], answer_id, verdict, tries)


async def c2_record(database: Database) -> tuple[str, int]:
    async with database.transaction() as db:
        record = (
            await db.scalars(
                select(MasteryRecord)
                .join(Concept, Concept.id == MasteryRecord.concept_id)
                .where(Concept.name == "Concept C2")
            )
        ).one()
        return record.state, record.tries


async def test_a_later_move_on_makes_a_gap_at_mastery(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    answer_id, question_id = await judge_c2(client, empty_database, ai, "probe")
    before = await c2_record(empty_database)

    await later(empty_database, answer_id, question_id, "move_on", 2)

    assert (before, await c2_record(empty_database)) == (("gap", 1), ("mastery", 2))


@pytest.mark.parametrize("verdict", ["probe", "reteach"])
async def test_a_later_probe_or_reteach_makes_a_concept_at_mastery_a_gap_again(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, verdict: Verdict
) -> None:
    answer_id, question_id = await judge_c2(client, empty_database, ai, "move_on")
    before = await c2_record(empty_database)

    await later(empty_database, answer_id, question_id, verdict, 2)

    assert (before, await c2_record(empty_database)) == (("mastery", 1), ("gap", 2))


async def test_the_record_keeps_the_highest_try(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    answer_id, question_id = await judge_c2(client, empty_database, ai, "probe")
    await later(empty_database, answer_id, question_id, "probe", 3)

    await later(empty_database, answer_id, question_id, "move_on", 2)

    assert await c2_record(empty_database) == ("mastery", 3)
