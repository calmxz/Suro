"""The tutor teaches the first objective in a conversation. Plain code keeps the record.

The routes check the limits and claim the learner's step. Each reply then runs in its own task:
see tutor_reply.
"""

from collections.abc import AsyncIterator
from typing import Annotated, Literal, cast

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from suro import tutor
from suro.database import Database
from suro.materials import NO_MATERIAL, Problem, claim_step, lock_learner, step_held
from suro.models import Concept, Learner, Material, Objective, TutorConversation, TutorTurn
from suro.outside import OutsideServices
from suro.replies import Text
from suro.tutor_reply import (
    Claim,
    Events,
    TeachingState,
    TutorEvent,
    TutorReplies,
    conversation_of,
)

MESSAGE_LIMIT = 5000
TOO_LONG_MESSAGE = (
    413,
    f"This message is longer than {MESSAGE_LIMIT:,} characters. Write a shorter message.",
)
EMPTY_MESSAGE = "The message is empty. Write a message first."
NOT_READY = "Suro has not finished reading this material."
STARTED = "The teaching of this material has started already."
NOT_STARTED = "The teaching of this material has not started yet."
ENDED = "The teaching of this objective is done. The quiz is the next step."
NO_OFFER = "Suro has no open offer of the quiz."
BUSY = "Suro is still working on a reply or a material. Wait until it is done, then try again."
USED_UP = "It can teach again on"

# The web app owns the words: "Explained", "Not yet", "Not asked yet", "Skipped", "Unavailable".
ConceptState = Literal["explained", "not_yet", "not_asked", "skipped", "unavailable"]


class LearnerMessage(BaseModel):
    text: Text


class OfferAnswer(BaseModel):
    accept: bool


class TurnView(BaseModel):
    role: Literal["learner", "tutor"]
    text: str


class PanelConcept(BaseModel):
    name: str
    state: ConceptState


class PanelObjective(BaseModel):
    title: str
    # The count of the panel, such as 2 of 5.
    explained: int
    concept_count: int
    concepts: list[PanelConcept]


class TeachingView(BaseModel):
    state: TeachingState
    # As the learner saw them: no note of code, no thinking, no advisor.
    turns: list[TurnView]
    objectives: list[PanelObjective]
    # Suro is still writing a reply for this learner, also after the connection broke.
    writing: bool


async def owned_material(db: AsyncSession, learner: Learner, material_id: int) -> Material:
    material = await db.scalar(
        select(Material).where(Material.id == material_id, Material.learner_id == learner.id)
    )
    if material is None:
        raise HTTPException(404, NO_MATERIAL)
    return material


async def turn_count(db: AsyncSession, conversation: TutorConversation | None) -> int:
    if conversation is None:
        return 0
    count = await db.scalar(
        select(func.count()).where(TutorTurn.conversation_id == conversation.id)
    )
    return count or 0


async def events_of(events: Events) -> AsyncIterator[TutorEvent]:
    while (event := await events.get()) is not None:
        yield event


def add_teaching_routes(
    app: FastAPI, database: Database, outside: OutsideServices, form: tutor.TutorForm
) -> None:
    replies = TutorReplies(database, outside, form)

    async def claim_start(material_id: int) -> Events:
        now = outside.clock.now()
        async with database.transaction() as db:
            learner = await lock_learner(db)
            material = await owned_material(db, learner, material_id)
            if material.status != "ready":
                raise HTTPException(409, NOT_READY)
            if await turn_count(db, await conversation_of(db, material.id)):
                raise HTTPException(409, STARTED)
            await claim_step(db, learner, now, used_up=USED_UP, busy=BUSY)
        # After the transaction: the task of the reply must not start inside it.
        return replies.start(Claim(learner.id, material_id, now))

    async def claim_answer(material_id: int, message: LearnerMessage) -> Events:
        # Before any AI call, and before the database.
        if not message.text.strip():
            raise HTTPException(400, EMPTY_MESSAGE)
        if len(message.text) > MESSAGE_LIMIT:
            raise HTTPException(*TOO_LONG_MESSAGE)
        now = outside.clock.now()
        async with database.transaction() as db:
            learner = await lock_learner(db)
            material = await owned_material(db, learner, material_id)
            conversation = await conversation_of(db, material.id)
            if not await turn_count(db, conversation):
                raise HTTPException(409, NOT_STARTED)
            if conversation is not None and conversation.state == "ended":
                raise HTTPException(409, ENDED)
            await claim_step(db, learner, now, used_up=USED_UP, busy=BUSY)
        return replies.answer(Claim(learner.id, material_id, now), message.text)

    async def view(material_id: int) -> TeachingView:
        now = outside.clock.now()
        async with database.transaction() as db:
            # The step before the turns: a reply saves its turns, and then ends the step.
            learner = (await db.scalars(select(Learner).where(Learner.spends_owner_budget))).one()
            await owned_material(db, learner, material_id)
            # A material that Suro reads holds the step too.
            reading = await db.scalar(
                select(
                    exists().where(
                        Material.learner_id == learner.id,
                        Material.status == "reading",
                        Material.step_started_at == learner.step_started_at,
                    )
                )
            )
            writing = step_held(learner, now) and not reading
            conversation = await conversation_of(db, material_id)
            turns = []
            if conversation is not None:
                turns = (
                    await db.scalars(
                        select(TutorTurn)
                        .where(TutorTurn.conversation_id == conversation.id)
                        .order_by(TutorTurn.position)
                    )
                ).all()
            rows = (
                await db.execute(
                    select(Objective, Concept)
                    .outerjoin(Concept, Concept.objective_id == Objective.id)
                    .where(Objective.material_id == material_id)
                    .order_by(Objective.position, Concept.position)
                )
            ).all()
        objectives: dict[int, PanelObjective] = {}
        for objective, concept in rows:
            panel = objectives.setdefault(
                objective.id,
                PanelObjective(title=objective.title, explained=0, concept_count=0, concepts=[]),
            )
            if concept is not None:
                # No concept has a verdict before the quiz (#59).
                panel.concepts.append(PanelConcept(name=concept.name, state="not_asked"))
                panel.concept_count += 1
        state: TeachingState = "not_started"
        if conversation is not None and turns:
            state = cast("TeachingState", conversation.state)
        return TeachingView(
            state=state,
            turns=[
                TurnView(role="learner" if turn.role == "user" else "tutor", text=turn.shown)
                for turn in turns
                if turn.shown is not None
            ],
            objectives=list(objectives.values()),
            writing=writing,
        )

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
            conversation = await conversation_of(db, material.id, lock=True)
            if conversation is None or conversation.state != "offer_open":
                raise HTTPException(409, NO_OFFER)
            if answer.accept:
                conversation.state, conversation.ended_because = "ended", "offer_accepted"
            else:
                conversation.state = "teaching"
        return await view(material_id)
