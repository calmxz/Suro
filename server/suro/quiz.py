"""The quiz of the objective: plain code shows each saved question, and the judge reads each answer.

The quiz does not claim the learner's step, because the judge of one answer runs while the
learner answers the next question. Each judge call claims its answer instead: see judging.
"""

from datetime import datetime

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from suro import tutor
from suro.database import Database
from suro.judging import STUCK_AFTER, JudgeClaim, QuizJudges
from suro.materials import Problem, check_budget, lock_learner, step_held
from suro.models import QuizAnswer
from suro.outside import OutsideServices
from suro.quiz_queries import add_turn, answers_of, begin_quiz, open_item, quiz_order, show_question
from suro.replies import Text
from suro.teaching import BUSY, check_text
from suro.teaching_view import TeachingView, owned_material, teaching_view
from suro.tutor_queries import conversation_of
from suro.tutor_reply import TutorReplies

NOT_ENDED = "The teaching of this objective has not ended yet, so its quiz cannot start."
STARTED = "The quiz of this objective has started already."
NO_QUIZ = "The quiz of this objective has not started."
NOT_OPEN = "This question has an answer already, or it is not the open question of the quiz."
NOTHING_TO_READ = "Suro has no answer of this quiz to read again."
USED_UP = "It can read your answers again on"
# The first try on each concept. Later tries come with #62.
FIRST_TRY = 1


class QuizAnswerBody(BaseModel):
    question_id: int
    text: Text


def add_quiz_routes(
    app: FastAPI, database: Database, outside: OutsideServices, replies: TutorReplies
) -> None:
    judges = QuizJudges(database, outside)

    async def view(material_id: int) -> TeachingView:
        return await teaching_view(database, replies, outside.clock, material_id)

    @app.post(
        "/api/materials/{material_id}/quiz/start",
        operation_id="startQuiz",
        responses={status: {"model": Problem} for status in (404, 409)},
    )
    async def start_quiz(material_id: int) -> TeachingView:
        """The learner starts the quiz after the teaching of the objective ended."""
        now = outside.clock.now()
        async with database.transaction() as db:
            learner = await lock_learner(db)
            material = await owned_material(db, learner, material_id)
            # A tutor reply that runs could land on the quiz.
            if step_held(learner, now):
                raise HTTPException(409, BUSY)
            conversation = await conversation_of(db, material.id, lock=True)
            if conversation is not None and conversation.state == "quiz":
                raise HTTPException(409, STARTED)
            if conversation is None or conversation.state != "ended":
                raise HTTPException(409, NOT_ENDED)
            await begin_quiz(db, conversation, now)
        return await view(material_id)

    @app.post(
        "/api/materials/{material_id}/quiz/answers",
        operation_id="answerQuiz",
        responses={status: {"model": Problem} for status in (400, 404, 409, 413, 429)},
    )
    async def answer_quiz(material_id: int, body: QuizAnswerBody) -> TeachingView:
        """Saves the answer and shows the next question. The judge reads the answer meanwhile."""
        # Before any AI call, and before the database.
        check_text(body.text)
        now = outside.clock.now()
        async with database.transaction() as db:
            learner = await lock_learner(db)
            material = await owned_material(db, learner, material_id)
            conversation = await conversation_of(db, material.id, lock=True)
            if conversation is None or conversation.state != "quiz":
                raise HTTPException(409, NO_QUIZ)
            items = await quiz_order(db, conversation.objective_id)
            answers = await answers_of(db, conversation.id)
            item = open_item(items, answers)
            if item is None or item.question.id != body.question_id:
                raise HTTPException(409, NOT_OPEN)
            await check_budget(db, now, used_up=USED_UP)
            # The claim of the judge call, in the transaction of the budget check.
            answer = QuizAnswer(
                conversation_id=conversation.id,
                quiz_question_id=item.question.id,
                try_number=FIRST_TRY,
                answer=body.text,
                created_at=now,
                judging_started_at=now,
            )
            db.add(answer)
            await db.flush()
            await add_turn(db, conversation.id, [tutor.learner_said(body.text)], body.text, now)
            if (following := open_item(items, [*answers, answer])) is not None:
                await show_question(db, conversation.id, following, now)
            claim = JudgeClaim(answer.id, learner.id, material.id, now)
        # After the transaction: the task of the judge must not start inside it.
        judges.start(claim)
        return await view(material_id)

    @app.post(
        "/api/materials/{material_id}/quiz/read-again",
        operation_id="readQuizAgain",
        responses={status: {"model": Problem} for status in (404, 409, 429)},
    )
    async def read_quiz_again(material_id: int) -> TeachingView:
        """The judge reads again each answer whose call broke off or was lost."""
        now = outside.clock.now()
        async with database.transaction() as db:
            learner = await lock_learner(db)
            material = await owned_material(db, learner, material_id)
            await check_budget(db, now, used_up=USED_UP)
            conversation = await conversation_of(db, material.id)
            answers = [] if conversation is None else await unread(db, conversation.id, now)
            if not answers:
                raise HTTPException(409, NOTHING_TO_READ)
            for answer in answers:
                answer.failure, answer.judging_started_at = None, now
            claims = [JudgeClaim(a.id, learner.id, material.id, now) for a in answers]
        for claim in claims:
            judges.start(claim)
        return await view(material_id)


async def unread(db: AsyncSession, conversation_id: int, now: datetime) -> list[QuizAnswer]:
    """The answers that a read again can read, locked: a broken judge call, or a lost one.

    The rule of judging.readable_again, in SQL.
    """
    return list(
        (
            await db.scalars(
                select(QuizAnswer)
                .where(
                    QuizAnswer.conversation_id == conversation_id,
                    QuizAnswer.verdict.is_(None),
                    or_(
                        QuizAnswer.failure == "broken",
                        and_(
                            QuizAnswer.failure.is_(None),
                            QuizAnswer.judging_started_at <= now - STUCK_AFTER,
                        ),
                    ),
                )
                .order_by(QuizAnswer.id)
                .with_for_update()
            )
        ).all()
    )
