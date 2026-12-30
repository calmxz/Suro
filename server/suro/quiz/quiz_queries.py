"""The questions of a quiz in order, and the turns that code adds to the tutor's conversation."""

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any, LiteralString
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from suro.models import (
    Concept,
    MasteryRecord,
    QuizAnswer,
    QuizQuestion,
    ShownAs,
    TutorConversation,
    TutorTurn,
)
from suro.prompt_text import quoted
from suro.tutor import tutor


@dataclass(frozen=True)
class QuizItem:
    """A quiz question, with its concept and its place among the questions of the concept."""

    question: QuizQuestion
    concept: str
    number: int
    types: list[str]
    # The concept is unavailable, or the learner left it for later, so no quiz asks the question.
    left_out: bool
    # The final assessment decided the concept, so an answer to the question counts no more.
    decided: bool


async def quiz_order(db: AsyncSession, objective_id: int) -> list[QuizItem]:
    """The quiz questions of an objective: one concept at a time, in the order of the concepts.

    A concept with no quiz question has no place in the quiz.
    """
    rows = (
        await db.execute(
            select(
                Concept.id,
                Concept.name,
                Concept.unavailable | Concept.for_later,
                MasteryRecord.assessed_at.is_not(None),
                QuizQuestion,
            )
            .join(QuizQuestion, QuizQuestion.concept_id == Concept.id)
            .outerjoin(MasteryRecord, MasteryRecord.concept_id == Concept.id)
            .where(Concept.objective_id == objective_id)
            .order_by(Concept.position, QuizQuestion.position)
        )
    ).all()
    by_concept: dict[int, tuple[str, bool, bool, list[QuizQuestion]]] = {}
    for concept_id, name, left_out, decided, question in rows:
        by_concept.setdefault(concept_id, (name, left_out, decided, []))[3].append(question)
    items = []
    for name, left_out, decided, group in by_concept.values():
        types = [question.type for question in group]
        items.extend(
            QuizItem(question, name, number, types, left_out, decided)
            for number, question in enumerate(group, 1)
        )
    return items


async def answers_of(db: AsyncSession, conversation_id: int) -> list[QuizAnswer]:
    query = (
        select(QuizAnswer)
        .where(QuizAnswer.conversation_id == conversation_id)
        .order_by(QuizAnswer.id)
    )
    return list((await db.scalars(query)).all())


async def lock_answers(db: AsyncSession, material_id: int) -> list[QuizAnswer]:
    """The answers of every quiz and every new try of the material that still count, locked.

    After the final assessment decided a concept, its quiz questions count no more: see ADR 0029.
    """
    decided = (
        select(QuizQuestion.id)
        .join(MasteryRecord, MasteryRecord.concept_id == QuizQuestion.concept_id)
        .where(MasteryRecord.assessed_at.is_not(None))
    )
    query = (
        select(QuizAnswer)
        .where(
            QuizAnswer.conversation_id.in_(
                select(TutorConversation.id).where(TutorConversation.material_id == material_id)
            ),
            QuizAnswer.quiz_question_id.is_(None) | QuizAnswer.quiz_question_id.not_in(decided),
        )
        .order_by(QuizAnswer.id)
        .with_for_update()
    )
    return list((await db.scalars(query)).all())


def open_item(items: list[QuizItem], answers: list[QuizAnswer]) -> QuizItem | None:
    """The first question of the quiz with no answer. See QuizItem.left_out."""
    answered = {answer.quiz_question_id for answer in answers}
    return next(
        (i for i in items if not i.left_out and i.question.id not in answered),
        None,
    )


async def next_item(db: AsyncSession, conversation: TutorConversation) -> QuizItem | None:
    """The question that the quiz of the conversation asks next."""
    items = await quiz_order(db, conversation.objective_id)
    return open_item(items, await answers_of(db, conversation.id))


async def has_quiz(db: AsyncSession, objective_id: int) -> bool:
    """The quiz of an objective that did not start has a question."""
    return open_item(await quiz_order(db, objective_id), []) is not None


async def add_turn(
    db: AsyncSession,
    conversation_id: int,
    content: list[dict[str, Any]],
    shown: str | None,
    now: datetime,
    *,
    shown_as: ShownAs | None = None,
    position: int | None = None,
    message_id: UUID | None = None,
) -> int:
    """Adds a user turn at the end of the conversation, and returns its position.

    The caller locks the conversation. A caller that knows the position saves a query.
    """
    if position is None:
        last = await db.scalar(
            select(func.max(TutorTurn.position)).where(TutorTurn.conversation_id == conversation_id)
        )
        position = 0 if last is None else last + 1
    db.add(
        TutorTurn(
            conversation_id=conversation_id,
            position=position,
            role="user",
            content=json.dumps(content),
            shown=shown,
            shown_as=shown_as,
            created_at=now,
            message_id=message_id,
        )
    )
    await db.flush()
    return position


async def save_answer(
    db: AsyncSession,
    conversation_id: int,
    quiz_question_id: int | None,
    try_number: int,
    text: str,
    now: datetime,
    *,
    message_id: UUID | None,
    try_question_id: int | None = None,
    after_results: bool = False,
) -> tuple[QuizAnswer, int]:
    """Saves the learner's answer as the claim of its judge call, and its turn.

    Returns the answer and the position of the turn. The caller checks the budget first, in the
    same transaction, and locks the conversation.
    """
    answer = QuizAnswer(
        conversation_id=conversation_id,
        quiz_question_id=quiz_question_id,
        try_number=try_number,
        try_question_id=try_question_id,
        after_results=after_results,
        answer=text,
        created_at=now,
        judging_started_at=now,
    )
    db.add(answer)
    await db.flush()
    position = await add_turn(
        db,
        conversation_id,
        [tutor.learner_said(text)],
        text,
        now,
        # The tutor writes the question of a new try, so the answer to one is a message like any other.
        shown_as="quiz_answer" if try_question_id is None else None,
        message_id=message_id,
    )
    return answer, position


async def show_question(
    db: AsyncSession,
    conversation_id: int,
    concept: str,
    question: str,
    now: datetime,
    *,
    what: LiteralString = "quiz question",
    position: int | None = None,
    message_id: UUID | None = None,
) -> None:
    """Code shows a saved question word for word, as the tutor's, in the conversation."""
    words = f"Suro showed the learner this {what} on {quoted(concept)}, word for word:\n{quoted(question)}"
    await add_turn(
        db,
        conversation_id,
        [tutor.note(words)],
        question,
        now,
        shown_as="tutor",
        position=position,
        message_id=message_id,
    )


async def begin_quiz(db: AsyncSession, conversation: TutorConversation, now: datetime) -> bool:
    """Starts the quiz of the conversation's objective with its first open question.

    After "Try again", that is the first question on the concept that Suro explained now.
    Returns False, and changes nothing, when the objective has no open question.
    """
    item = await next_item(db, conversation)
    if item is None:
        return False
    conversation.state = "quiz"
    await show_question(db, conversation.id, item.concept, item.question.question, now)
    return True
