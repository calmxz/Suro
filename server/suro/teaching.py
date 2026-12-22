"""The tutor teaches the first objective in a conversation. Plain code keeps the record.

The routes check the limits and claim the learner's step. Each reply then runs in its own task:
see tutor_reply.
"""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from suro.database import Database
from suro.materials import Claim, Problem, claim_step, lock_learner, step_held
from suro.models import ConversationState, Learner, Material, TutorConversation, TutorTurn
from suro.outside import OutsideServices
from suro.quiz_queries import begin_quiz
from suro.replies import Text
from suro.teaching_view import TeachingView, owned_material, teaching_view
from suro.tutor_events import Events, TutorEvent
from suro.tutor_queries import conversation_of
from suro.tutor_reply import TutorReplies

MESSAGE_LIMIT = 5000
TOO_LONG_MESSAGE = (
    413,
    f"This message is longer than {MESSAGE_LIMIT:,} characters. Write a shorter message.",
)
EMPTY_MESSAGE = "The message is empty. Write a message first."
NOT_READY = "Suro has not finished reading this material."
STARTED = "The teaching of this material has started already."
NOT_STARTED = "The teaching of this material has not started yet."
QUIZ_STARTED = "The quiz of this objective has started. Answer the question of the quiz."
# The states that take a message to the tutor.
MESSAGE_STATES: tuple[ConversationState, ...] = ("teaching", "offer_open", "ended")
# The words that refuse a message to the tutor in each other state.
NO_MESSAGE_NOW: dict[ConversationState, str] = {
    "quiz": QUIZ_STARTED,
    "gap_unclear": "Suro is waiting for what is unclear about this concept. Write it there.",
    "gap_question": "Answer the new question on this concept first, or come back to it later.",
    "gap_last": "Suro is about to teach this concept again. Let it do that first.",
    "went_on": "You chose to go on. Suro cannot teach the next objective yet.",
    "on_break": "You are on a break. Suro cannot teach the next objective yet.",
}
NO_OFFER = "Suro has no open offer of the quiz."
# Here and not in quiz, which imports this module.
NO_QUESTION = "This objective has no quiz question, so its quiz cannot start."
BUSY = "Suro is still working on a reply or a material. Wait until it is done, then try again."
USED_UP = "It can teach again on"


class LearnerMessage(BaseModel):
    text: Text


class OfferAnswer(BaseModel):
    accept: bool


def check_text(text: str) -> None:
    """Refuses an empty text, or one that is too long, of a message or a quiz answer."""
    if not text.strip():
        raise HTTPException(400, EMPTY_MESSAGE)
    if len(text) > MESSAGE_LIMIT:
        raise HTTPException(*TOO_LONG_MESSAGE)


async def turn_count(db: AsyncSession, conversation: TutorConversation | None) -> int:
    if conversation is None:
        return 0
    count = await db.scalar(
        select(func.count()).where(TutorTurn.conversation_id == conversation.id)
    )
    return count or 0


async def before_teaching(
    db: AsyncSession, material_id: int, *, started: str
) -> tuple[Learner, Material]:
    """The learner, locked, and the material. Refuses after the first turn, with these words."""
    learner = await lock_learner(db)
    material = await owned_material(db, learner, material_id)
    if material.status != "ready":
        raise HTTPException(409, NOT_READY)
    if await turn_count(db, await conversation_of(db, material.id)):
        raise HTTPException(409, started)
    return learner, material


async def events_of(events: Events) -> AsyncIterator[TutorEvent]:
    while (event := await events.get()) is not None:
        yield event


def add_teaching_routes(
    app: FastAPI, database: Database, outside: OutsideServices, replies: TutorReplies
) -> None:
    async def claim_start(material_id: int) -> Events:
        now = outside.clock.now()
        async with database.transaction() as db:
            learner, _ = await before_teaching(db, material_id, started=STARTED)
            await claim_step(db, learner, now, used_up=USED_UP, busy=BUSY)
        # After the transaction: the task of the reply must not start inside it.
        return replies.start(Claim(learner.id, material_id, now))

    async def claim_answer(material_id: int, message: LearnerMessage) -> Events:
        # Before any AI call, and before the database.
        check_text(message.text)
        now = outside.clock.now()
        async with database.transaction() as db:
            learner = await lock_learner(db)
            material = await owned_material(db, learner, material_id)
            conversation = await conversation_of(db, material.id)
            if not await turn_count(db, conversation):
                raise HTTPException(409, NOT_STARTED)
            if conversation is not None and conversation.state not in MESSAGE_STATES:
                raise HTTPException(409, NO_MESSAGE_NOW[conversation.state])
            await claim_step(db, learner, now, used_up=USED_UP, busy=BUSY)
        return replies.answer(Claim(learner.id, material_id, now), message.text)

    async def view(material_id: int) -> TeachingView:
        return await teaching_view(database, replies, outside.clock, material_id)

    @app.get(
        "/api/materials/{material_id}/teaching",
        operation_id="getTeaching",
        responses={404: {"model": Problem}},
    )
    async def get_teaching(material_id: int) -> TeachingView:
        """Everything that the screen of the teaching shows."""
        return await view(material_id)

    @app.post(
        "/api/materials/{material_id}/teaching/start",
        operation_id="startTeaching",
        responses={status: {"model": Problem} for status in (404, 409, 429)},
    )
    async def start_teaching(
        events: Annotated[Events, Depends(claim_start)],
    ) -> AsyncIterator[TutorEvent]:
        """Streams the tutor's first reply, as newline-delimited JSON."""
        async for event in events_of(events):
            yield event

    @app.post(
        "/api/materials/{material_id}/teaching/messages",
        operation_id="sendMessage",
        responses={status: {"model": Problem} for status in (400, 404, 409, 413, 429)},
    )
    async def send_message(
        events: Annotated[Events, Depends(claim_answer)],
    ) -> AsyncIterator[TutorEvent]:
        """Streams the tutor's reply to the learner's message, as newline-delimited JSON."""
        async for event in events_of(events):
            yield event

    @app.post(
        "/api/materials/{material_id}/teaching/offer",
        operation_id="answerQuizOffer",
        responses={status: {"model": Problem} for status in (404, 409)},
    )
    async def answer_quiz_offer(material_id: int, answer: OfferAnswer) -> TeachingView:
        """The learner takes the quiz now, which ends the teaching, or goes on learning."""
        async with database.transaction() as db:
            learner = await lock_learner(db)
            material = await owned_material(db, learner, material_id)
            # A reply that runs could land on an ended teaching.
            if step_held(learner, outside.clock.now()):
                raise HTTPException(409, BUSY)
            conversation = await conversation_of(db, material.id, lock=True)
            if conversation is None or conversation.state != "offer_open":
                raise HTTPException(409, NO_OFFER)
            if answer.accept:
                conversation.ended_because = "offer_accepted"
                # The refusal rolls back the transaction, with the line above.
                if not await begin_quiz(db, conversation, outside.clock.now()):
                    raise HTTPException(409, NO_QUESTION)
            else:
                conversation.state = "teaching"
        return await view(material_id)
