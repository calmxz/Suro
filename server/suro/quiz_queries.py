"""The questions of a quiz in order, and the turns that code adds to the tutor's conversation."""

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from suro import tutor
from suro.models import Concept, QuizAnswer, QuizQuestion, TutorConversation, TutorTurn


@dataclass(frozen=True)
class QuizItem:
    """A quiz question, with its concept and its place among the questions of the concept."""

    question: QuizQuestion
    concept: str
    number: int
    count: int
    types: list[str]


async def quiz_order(db: AsyncSession, objective_id: int) -> list[QuizItem]:
    """The quiz questions of an objective: one concept at a time, in the order of the concepts.

    A concept with no quiz question has no place in the quiz.
    """
    rows = (
        await db.execute(
            select(Concept.id, Concept.name, QuizQuestion)
            .join(QuizQuestion, QuizQuestion.concept_id == Concept.id)
            .where(Concept.objective_id == objective_id)
            .order_by(Concept.position, QuizQuestion.position)
        )
    ).all()
    by_concept: dict[int, list[QuizQuestion]] = {}
    for concept_id, _, question in rows:
        by_concept.setdefault(concept_id, []).append(question)
    return [
        QuizItem(
            question,
            name,
            by_concept[concept_id].index(question) + 1,
            len(by_concept[concept_id]),
            [q.type for q in by_concept[concept_id]],
        )
        for concept_id, name, question in rows
    ]


async def answers_of(db: AsyncSession, conversation_id: int) -> list[QuizAnswer]:
    return list(
        (
            await db.scalars(
                select(QuizAnswer)
                .where(QuizAnswer.conversation_id == conversation_id)
                .order_by(QuizAnswer.id)
            )
        ).all()
    )


def open_item(items: list[QuizItem], answers: list[QuizAnswer]) -> QuizItem | None:
    """The first question of the quiz with no answer."""
    answered = {answer.quiz_question_id for answer in answers}
    return next((item for item in items if item.question.id not in answered), None)


async def add_turn(
    db: AsyncSession,
    conversation_id: int,
    content: list[dict[str, Any]],
    shown: str,
    now: datetime,
    *,
    shown_as: str | None = None,
) -> None:
    """Adds a user turn at the end of the conversation. The caller locks the conversation."""
    last = await db.scalar(
        select(func.max(TutorTurn.position)).where(TutorTurn.conversation_id == conversation_id)
    )
    db.add(
        TutorTurn(
            conversation_id=conversation_id,
            position=0 if last is None else last + 1,
            role="user",
            content=json.dumps(content),
            shown=shown,
            shown_as=shown_as,
            created_at=now,
        )
    )
    await db.flush()


async def show_question(
    db: AsyncSession, conversation_id: int, item: QuizItem, now: datetime
) -> None:
    """Code shows a saved quiz question word for word, as the tutor's, in the conversation."""
    words = (
        f'Suro showed the learner this quiz question on "{item.concept}", word for word:\n'
        f"{item.question.question}"
    )
    await add_turn(
        db, conversation_id, [tutor.note(words)], item.question.question, now, shown_as="tutor"
    )


async def begin_quiz(db: AsyncSession, conversation: TutorConversation, now: datetime) -> None:
    """Starts the quiz of the conversation's objective with its first question."""
    conversation.state = "quiz"
    items = await quiz_order(db, conversation.objective_id)
    if items:
        await show_question(db, conversation.id, items[0], now)
