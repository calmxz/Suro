"""The quiz of the objective: plain code shows each saved question, and the judge reads each answer.

The quiz does not claim the learner's step, because the judge of one answer runs while the
learner answers the next question. Each judge call claims its answer instead: see judging.
"""

from uuid import UUID

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from suro.database import Database
from suro.gap.gap_rules import AFTER_QUIZ, QUIZ_STATES
from suro.judge.judging import JudgeClaim, claim_again
from suro.material.materials import Problem, check_budget, lock_learner, step_held
from suro.outside import OutsideServices
from suro.quiz.quiz_judging import QuizJudges
from suro.quiz.quiz_queries import (
    answers_of,
    begin_quiz,
    lock_answers,
    open_item,
    quiz_order,
    save_answer,
    show_question,
)
from suro.replies import Text
from suro.teaching.teaching import BUSY, NO_QUESTION, MessageId, check_text
from suro.teaching.teaching_view import TeachingView, owned_material, teaching_view
from suro.tutor.tutor_queries import conversation_of, has_message
from suro.tutor.tutor_reply import TutorReplies

NOT_ENDED = "The teaching of this objective has not ended yet, so its quiz cannot start."
STARTED = "The quiz of this objective has started already."
NO_QUIZ = "The quiz of this objective has not started."
QUIZ_OVER = "The quiz of this objective is over, so it takes no more answers."
NOT_OPEN = "This question has an answer already, or it is not the open question of the quiz."
NOTHING_TO_READ = "Suro has no answer to read again."
USED_UP = "It can read your answers again on"
# The first try on each concept. The later tries come after the quiz: see gap.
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
            if conversation is not None and conversation.state in QUIZ_STATES:
                raise HTTPException(409, STARTED)
            if conversation is None or conversation.state != "ended":
                raise HTTPException(409, NOT_ENDED)
            if not await begin_quiz(db, conversation, now):
                raise HTTPException(409, NO_QUESTION)
        return await view(material_id)

    async def claim_answer(
        material_id: int, body: QuizAnswerBody, message_id: UUID | None
    ) -> JudgeClaim | None:
        """Saves the answer with the claim of its judge call. None: it is saved already."""
        now = outside.clock.now()
        async with database.transaction() as db:
            learner = await lock_learner(db)
            material = await owned_material(db, learner, material_id)
            if await has_message(db, material.id, message_id):
                return None
            conversation = await conversation_of(db, material.id, lock=True)
            if conversation is not None and conversation.state in AFTER_QUIZ:
                raise HTTPException(409, QUIZ_OVER)
            if conversation is None or conversation.state != "quiz":
                raise HTTPException(409, NO_QUIZ)
            items = await quiz_order(db, conversation.objective_id)
            answers = await answers_of(db, conversation.id)
            item = open_item(items, answers)
            if item is None or item.question.id != body.question_id:
                raise HTTPException(409, NOT_OPEN)
            await check_budget(db, now, used_up=USED_UP)
            # The claim of the judge call, in the transaction of the budget check.
            answer, position = await save_answer(
                db,
                conversation.id,
                item.question.id,
                FIRST_TRY,
                body.text,
                now,
                message_id=message_id,
                after_results=conversation.again_concept_id is not None,
            )
            if (following := open_item(items, [*answers, answer])) is not None:
                await show_question(
                    db,
                    conversation.id,
                    following.concept,
                    following.question.question,
                    now,
                    position=position + 1,
                )
            else:
                # The quiz after "Try again" is over, so the learner leaves its concept.
                conversation.gap_concept_id = None
            return JudgeClaim(answer.id, learner.id, material.id, now)

    @app.post(
        "/api/materials/{material_id}/quiz/answers",
        operation_id="answerQuiz",
        responses={status: {"model": Problem} for status in (400, 404, 409, 413, 429)},
    )
    async def answer_quiz(
        material_id: int, body: QuizAnswerBody, message_id: MessageId = None
    ) -> TeachingView:
        """Saves the answer and shows the next question. The judge reads the answer meanwhile."""
        # Before any AI call, and before the database.
        check_text(body.text)
        claim = await claim_answer(material_id, body, message_id)
        # After the transaction: the task of the judge must not start inside it.
        if claim is not None:
            judges.start(claim)
        return await view(material_id)

    @app.post(
        "/api/materials/{material_id}/quiz/read-again",
        operation_id="readQuizAgain",
        responses={status: {"model": Problem} for status in (404, 409, 429)},
    )
    async def read_quiz_again(material_id: int) -> TeachingView:
        """The judge reads again each answer whose call broke off or was lost, in every quiz."""
        now = outside.clock.now()
        async with database.transaction() as db:
            learner = await lock_learner(db)
            material = await owned_material(db, learner, material_id)
            await check_budget(db, now, used_up=USED_UP)
            answers = claim_again(await lock_answers(db, material.id), now)
            if not answers:
                raise HTTPException(409, NOTHING_TO_READ)
            claims = [JudgeClaim(a.id, learner.id, material.id, now) for a in answers]
        for claim in claims:
            judges.start(claim)
        return await view(material_id)
