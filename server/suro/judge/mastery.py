"""Code's mastery record: the only writer of a concept's state and of each latest verdict.

Time alone changes nothing in a record: only a new verdict does.
"""

from collections.abc import Sequence
from datetime import datetime
from typing import Literal, cast

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from suro.judge.judge import Verdict
from suro.models import Concept, MasteryRecord, QuestionVerdict, QuizQuestion

State = Literal["gap", "mastery"]


def concept_state(verdicts: list[Verdict | None]) -> State | None:
    """The state of a concept from the latest verdict of each of its quiz questions.

    None for a question with no verdict. No verdict at all: not checked, which is None.
    """
    if all(verdict is None for verdict in verdicts):
        return None
    return "mastery" if all(verdict == "move_on" for verdict in verdicts) else "gap"


async def record_verdict(
    db: AsyncSession,
    concept_id: int,
    question_ids: Sequence[int],
    answer_id: int,
    verdict: Verdict,
    try_number: int,
) -> None:
    """Records the latest verdict of these quiz questions of a concept, and the concept's state.

    One answer to a new try can count for more than one question: see ADR 0034.

    It does not change the record of a concept that the final assessment decided: the assessment has
    the last word. It writes in the caller's transaction.
    """
    # Two judges of one concept save one after the other, so each reads the other's verdict.
    await db.get_one(Concept, concept_id, with_for_update=True)
    await db.execute(
        insert(QuestionVerdict)
        .values(
            [
                {"quiz_question_id": id_, "verdict": verdict, "answer_id": answer_id}
                for id_ in question_ids
            ]
        )
        .on_conflict_do_update(
            index_elements=[QuestionVerdict.quiz_question_id],
            set_={"verdict": verdict, "answer_id": answer_id},
        )
    )
    latest = (
        await db.scalars(
            select(QuestionVerdict.verdict)
            .select_from(QuizQuestion)
            .outerjoin(QuestionVerdict, QuestionVerdict.quiz_question_id == QuizQuestion.id)
            .where(QuizQuestion.concept_id == concept_id)
            .order_by(QuizQuestion.position)
        )
    ).all()
    # The database holds only the verdicts that this function wrote.
    state = concept_state(cast("list[Verdict | None]", list(latest)))
    if state is None:
        return
    record = await db.get(MasteryRecord, concept_id, with_for_update=True)
    if record is None:
        db.add(MasteryRecord(concept_id=concept_id, state=state, tries=try_number))
        return
    if record.assessed_at is None:
        record.state, record.tries = state, max(record.tries, try_number)


async def record_new_try(db: AsyncSession, concept_id: int, state: State, try_number: int) -> None:
    """Records a verdict on a new try after the final assessment, and the state that it gives.

    It writes in the caller's transaction.
    """
    record = await db.get_one(MasteryRecord, concept_id, with_for_update=True)
    record.state, record.tries = state, try_number


async def record_assessment(db: AsyncSession, concept_id: int, state: State, now: datetime) -> None:
    """Records what the final assessment or a later check decided. It counts as the first try.

    It writes in the caller's transaction.
    """
    record = await db.get(MasteryRecord, concept_id, with_for_update=True)
    if record is None:
        record = MasteryRecord(concept_id=concept_id)
        db.add(record)
    record.state, record.tries, record.assessed_at = state, 1, now
