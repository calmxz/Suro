"""The two things to send at the open question of a new try: an answer, or a side question.

The judge reads an answer, which uses the try. The tutor replies to a side question, and the
question stays open: see ADR 0035.
"""

from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from suro.database import Database
from suro.gap.gap_models import TryQuestion
from suro.gap.gap_rules import concept_in_work
from suro.gap.side_question import reply_aside, side_failure
from suro.judge.judging import JudgeClaim
from suro.material.materials import Claim, Problem, check_budget, claim_step
from suro.models import TutorConversation
from suro.outside import OutsideServices
from suro.quiz.quiz import USED_UP as JUDGE_USED_UP
from suro.quiz.quiz_judging import QuizJudges
from suro.quiz.quiz_queries import save_answer
from suro.replies import Text
from suro.teaching.teaching import (
    BUSY,
    USED_UP,
    MessageId,
    StreamedEvent,
    check_text,
    locked_conversation,
    streamed,
)
from suro.teaching.teaching_view import TeachingView, teaching_view
from suro.tutor.tutor_events import Events
from suro.tutor.tutor_queries import has_message
from suro.tutor.tutor_reply import Said, TutorReplies

NO_OPEN_QUESTION = "Suro has no open question of a new try."
OTHER_QUESTION = "This is not the open question any more, so Suro did not take this answer."
ASKED_AT_OTHER = "This is not the open question any more, so Suro did not take your question."
STILL_REPLYING = "Suro is still writing a reply. Wait until it is done, then send your answer."


class GapAnswer(BaseModel):
    # The question of a new try that the screen shows.
    question_id: int
    text: Text


class SideQuestion(BaseModel):
    # The question of a new try that the screen shows, which stays open.
    question_id: int
    text: Text


async def open_question(
    db: AsyncSession, conversation: TutorConversation, question_id: int, refusal: str
) -> TryQuestion:
    """The question of the try that has no answer yet. It refuses when it is not this one.

    The refusal is the words of the 409 when another question is open.
    """
    if conversation.state != "gap_question":
        raise HTTPException(409, NO_OPEN_QUESTION)
    concept = await concept_in_work(db, conversation)
    question = concept.pending
    if question is None or concept.pending_answer is not None:
        raise HTTPException(409, NO_OPEN_QUESTION)
    if question.id != question_id:
        raise HTTPException(409, refusal)
    return question


def add_open_try_routes(
    app: FastAPI, database: Database, outside: OutsideServices, replies: TutorReplies
) -> None:
    judges = QuizJudges(database, outside)
    # The materials with a side question whose step is claimed, and whose reply does not run yet.
    asking: set[int] = set()

    async def view(material_id: int) -> TeachingView:
        return await teaching_view(database, replies, outside.clock, material_id)

    async def claim_side_question(
        material_id: int, body: SideQuestion, message_id: MessageId = None
    ) -> Events:
        # Before any AI call, and before the database.
        check_text(body.text)
        now = outside.clock.now()
        claimed = False
        try:
            async with database.transaction() as db:
                learner, _, conversation = await locked_conversation(
                    db, material_id, NO_OPEN_QUESTION
                )
                if (earlier := await replies.earlier(db, material_id, message_id)) is not None:
                    return earlier
                await open_question(db, conversation, body.question_id, ASKED_AT_OTHER)
                await claim_step(db, learner, now, used_up=USED_UP, busy=BUSY)
                # Under the lock of the learner, which claim_answer takes too.
                asking.add(material_id)
                claimed = True
            claim = Claim(learner.id, material_id, now, message_id)
            # After the transaction: the task of the reply must not start inside it.
            return replies.run(
                claim,
                lambda emit: reply_aside(replies, claim, body.question_id, body.text, emit),
                words=side_failure,
                said=Said(body.text, try_question_id=body.question_id),
            )
        finally:
            if claimed:
                asking.discard(material_id)

    @app.post(
        "/api/materials/{material_id}/gap/ask",
        operation_id="askFirst",
        responses={status: {"model": Problem} for status in (400, 404, 409, 413, 429)},
    )
    async def ask_first(
        material_id: int, events: Annotated[Events, Depends(claim_side_question)]
    ) -> AsyncIterator[StreamedEvent]:
        """Streams the tutor's reply to a side question, as newline-delimited JSON.

        The question of the try stays open, and no try is used.
        """
        async for event in streamed(events, lambda: view(material_id)):
            yield event

    async def claim_answer(
        material_id: int, body: GapAnswer, message_id: UUID | None
    ) -> JudgeClaim | None:
        """Saves the answer with the claim of its judge call. None: it is saved already."""
        now = outside.clock.now()
        async with database.transaction() as db:
            learner, material, conversation = await locked_conversation(
                db, material_id, NO_OPEN_QUESTION
            )
            if await has_message(db, material.id, message_id):
                return None
            question = await open_question(db, conversation, body.question_id, OTHER_QUESTION)
            # The answer would take the place in the conversation of the reply that runs, and Suro
            # could not save that paid reply. A step alone does not tell: it can be of another material.
            if material_id in asking or any(
                reply.claim.material_id == material_id for reply in replies.running.values()
            ):
                raise HTTPException(409, STILL_REPLYING)
            await check_budget(db, now, used_up=JUDGE_USED_UP)
            # The claim of the judge call, in the transaction of the budget check. It keeps the
            # first quiz question of the try, if any, and one question has one answer.
            answer, _ = await save_answer(
                db,
                conversation.id,
                question.quiz_question_id,
                question.try_number,
                body.text,
                now,
                message_id=message_id,
                try_question_id=question.id,
            )
            return JudgeClaim(answer.id, learner.id, material.id, now)

    @app.post(
        "/api/materials/{material_id}/gap/answers",
        operation_id="answerGap",
        responses={status: {"model": Problem} for status in (400, 404, 409, 413, 429)},
    )
    async def answer_gap(
        material_id: int, body: GapAnswer, message_id: MessageId = None
    ) -> TeachingView:
        """Saves the answer to the question of the try. The judge reads it meanwhile."""
        # Before any AI call, and before the database.
        check_text(body.text)
        claim = await claim_answer(material_id, body, message_id)
        # After the transaction: the task of the judge must not start inside it.
        if claim is not None:
            judges.start(claim)
        return await view(material_id)
