"""The tutor teaches each objective in a conversation. Plain code keeps the record.

The routes check the limits and claim the learner's step. Each reply then runs in its own task:
see tutor_reply.
"""

from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from suro.database import Database
from suro.gap.gap_rules import GAP_STATES, objective_over
from suro.material.materials import Claim, Problem, claim_step, lock_learner, step_held
from suro.models import ConversationState, Learner, Material, Objective, TutorConversation
from suro.outside import OutsideServices
from suro.quiz.quiz_queries import begin_quiz
from suro.replies import Text
from suro.teaching import teaching_reply
from suro.teaching.message_box import MESSAGE_STATES
from suro.teaching.teaching_view import TeachingView, owned_material, teaching_view
from suro.tutor.tutor_events import Events, Failed, Replied, Restarted, TextPiece, TutorEvent
from suro.tutor.tutor_queries import conversation_of, next_of, objectives_of
from suro.tutor.tutor_reply import TutorReplies

MESSAGE_LIMIT = 5000
TOO_LONG_MESSAGE = (
    413,
    f"This message is longer than {MESSAGE_LIMIT:,} characters. Write a shorter message.",
)
EMPTY_MESSAGE = "The message is empty. Write a message first."
NOT_READY = "Suro has not finished reading this material."
STARTED = (
    "Suro works on an objective of this material with you now. The next one opens after its quiz."
)
IN_A_TRY = "You work on an open idea now. Finish it, or come back to it later."
NO_NEXT = "You went through every objective of this material, so Suro has no next one."
NOT_STARTED = "The teaching of this material has not started yet."
QUIZ_STARTED = "The quiz of this objective has started. Answer the question of the quiz."
# The words that refuse a message to the tutor in each other state.
NO_MESSAGE_NOW: dict[ConversationState, str] = {
    "not_started": NOT_STARTED,
    "quiz": QUIZ_STARTED,
    "gap_unclear": "Suro is waiting for what is unclear about this concept. Write it there.",
    "gap_question": "Answer the new question on this concept first, or come back to it later.",
    "gap_last": "Suro is about to teach this concept again. Let it do that first.",
    "assessment": "You take the final assessment now. Answer its question.",
    "on_break": "You are on a break. Go on to the next objective, or work on an open idea.",
}
NO_OFFER = "Suro has no open offer of the quiz."
# Here and not in quiz, which imports this module.
NO_QUESTION = "This objective has no quiz question, so its quiz cannot start."
BUSY = "Suro is still working on a reply or a material. Wait until it is done, then try again."
USED_UP = "It can teach again on"


class SavedReply(BaseModel):
    """The reply is saved. The screen shows the view, so it never works out what else moved."""

    type: Literal["replied"] = "replied"
    teaching: TeachingView


# The ID that the screen gives a request whose answer can get lost, in the header Message-Id. The
# same request again has the same ID: Suro then gives the saved result, and pays nothing.
MessageId = Annotated[UUID | None, Header()]

# What the learner app gets of a streamed reply.
StreamedEvent = Annotated[TextPiece | Restarted | SavedReply | Failed, Field(discriminator="type")]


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


async def ready_material(db: AsyncSession, material_id: int) -> tuple[Learner, Material]:
    """The learner, locked, and the material, which Suro has read."""
    learner = await lock_learner(db)
    material = await owned_material(db, learner, material_id)
    if material.status != "ready":
        raise HTTPException(409, NOT_READY)
    return learner, material


async def locked_conversation(
    db: AsyncSession, material_id: int, refusal: str
) -> tuple[Learner, Material, TutorConversation]:
    """The learner's conversation on the material, locked, in the order of the locks.

    The refusal is the words of the 409 when the material has no conversation.
    """
    learner = await lock_learner(db)
    material = await owned_material(db, learner, material_id)
    conversation = await conversation_of(db, material.id, lock=True)
    if conversation is None:
        raise HTTPException(409, refusal)
    return learner, material, conversation


async def objective_to_open(db: AsyncSession, material_id: int, now: datetime) -> Objective:
    """The first objective, or the next one. Refuses before the quiz of the current one is over."""
    conversation = await conversation_of(db, material_id)
    if conversation is not None and not await objective_over(db, conversation, now):
        raise HTTPException(409, IN_A_TRY if conversation.state in GAP_STATES else STARTED)
    entry = await next_of(db, material_id, await objectives_of(db, material_id))
    if entry is None:
        raise HTTPException(409, NO_NEXT)
    return entry.objective


async def events_of(events: Events) -> AsyncIterator[TutorEvent]:
    while (event := await events.get()) is not None:
        yield event


async def streamed(
    events: Events, view: Callable[[], Awaitable[TeachingView]]
) -> AsyncIterator[StreamedEvent]:
    """The events for the learner app. If the view fails, the stream breaks off: the reply is
    saved, and the screen asks for it, as after each lost connection."""
    async for event in events_of(events):
        yield SavedReply(teaching=await view()) if isinstance(event, Replied) else event


def add_teaching_routes(
    app: FastAPI, database: Database, outside: OutsideServices, replies: TutorReplies
) -> None:
    @replies.claiming()
    async def claim_start(material_id: int, message_id: MessageId = None) -> Events:
        now = outside.clock.now()
        async with database.transaction() as db:
            learner, _ = await ready_material(db, material_id)
            if (earlier := await replies.earlier(db, material_id, message_id)) is not None:
                return earlier
            objective = await objective_to_open(db, material_id, now)
            await claim_step(db, learner, now, used_up=USED_UP, busy=BUSY)
        # After the transaction: the task of the reply must not start inside it.
        return teaching_reply.start(
            replies, Claim(learner.id, material_id, now, message_id), objective.id
        )

    @replies.claiming()
    async def claim_answer(
        material_id: int, message: LearnerMessage, message_id: MessageId = None
    ) -> Events:
        # Before any AI call, and before the database.
        check_text(message.text)
        now = outside.clock.now()
        async with database.transaction() as db:
            learner = await lock_learner(db)
            material = await owned_material(db, learner, material_id)
            if (earlier := await replies.earlier(db, material_id, message_id)) is not None:
                return earlier
            conversation = await conversation_of(db, material.id)
            state = "not_started" if conversation is None else conversation.state
            if state not in MESSAGE_STATES:
                raise HTTPException(409, NO_MESSAGE_NOW[state])
            await claim_step(db, learner, now, used_up=USED_UP, busy=BUSY)
        return teaching_reply.answer(
            replies, Claim(learner.id, material_id, now, message_id), message.text
        )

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
        responses={status: {"model": Problem} for status in (404, 409, 429, 503)},
    )
    async def start_teaching(
        material_id: int, events: Annotated[Events, Depends(claim_start)]
    ) -> AsyncIterator[StreamedEvent]:
        """Starts the first objective, or the next one after a quiz.

        Streams the tutor's first reply on it, as newline-delimited JSON.
        """
        async for event in streamed(events, lambda: view(material_id)):
            yield event

    @app.post(
        "/api/materials/{material_id}/teaching/messages",
        operation_id="sendMessage",
        responses={status: {"model": Problem} for status in (400, 404, 409, 413, 429, 503)},
    )
    async def send_message(
        material_id: int, events: Annotated[Events, Depends(claim_answer)]
    ) -> AsyncIterator[StreamedEvent]:
        """Streams the tutor's reply to the learner's message, as newline-delimited JSON."""
        async for event in streamed(events, lambda: view(material_id)):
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
