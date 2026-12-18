"""The tutor teaches the first objective in a conversation. Plain code keeps the record.

The routes check the limits and claim the learner's step. Each reply then runs in its own task:
see tutor_reply.
"""

from collections.abc import AsyncIterator
from typing import Annotated, Literal, cast

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from suro import tutor
from suro.database import Database
from suro.materials import NO_MATERIAL, Problem, claim_step, lock_learner, step_held
from suro.models import Concept, Learner, Material, Objective, TutorConversation, TutorTurn
from suro.outside import OutsideServices
from suro.replies import Text
from suro.tutor_events import Events, TeachingState, TutorEvent
from suro.tutor_queries import conversation_of
from suro.tutor_reply import Claim, TutorReplies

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
    # Suro is still writing a reply on this material, also after the connection broke.
    writing: bool
    # The words of the last reply on this material if it failed, until the next reply starts.
    failure: str | None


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
        # Before the turns. A reply ends after it saved its turns and ended its step. The
        # service runs as one copy, so this process holds every reply: see ADR 0002.
        writing = material_id in replies.running.values()
        failure = replies.failed.get(material_id)
        async with database.transaction() as db:
            learner = (await db.scalars(select(Learner).where(Learner.spends_owner_budget))).one()
            await owned_material(db, learner, material_id)
            conversation = await conversation_of(db, material_id)
            turns = []
            if conversation is not None:
                turns = (
                    await db.execute(
                        select(TutorTurn.role, TutorTurn.shown)
                        .where(TutorTurn.conversation_id == conversation.id)
                        .order_by(TutorTurn.position)
                    )
                ).all()
            rows = (
                await db.execute(
                    select(Objective.id, Objective.title, Concept.name)
                    .outerjoin(Concept, Concept.objective_id == Objective.id)
                    .where(Objective.material_id == material_id)
                    .order_by(Objective.position, Concept.position)
                )
            ).all()
        objectives: dict[tuple[int, str], list[PanelConcept]] = {}
        for objective_id, title, name in rows:
            concepts = objectives.setdefault((objective_id, title), [])
            if name is not None:
                # No concept has a verdict before the quiz (#59).
                concepts.append(PanelConcept(name=name, state="not_asked"))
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
            objectives=[
                PanelObjective(
                    title=title, explained=0, concept_count=len(concepts), concepts=concepts
                )
                for (_, title), concepts in objectives.items()
            ],
            writing=writing,
            failure=failure,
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
            # A reply that runs could land on an ended teaching.
            if step_held(learner, outside.clock.now()):
                raise HTTPException(409, BUSY)
            conversation = await conversation_of(db, material.id, lock=True)
            if conversation is None or conversation.state != "offer_open":
                raise HTTPException(409, NO_OFFER)
            if answer.accept:
                conversation.state, conversation.ended_because = "ended", "offer_accepted"
            else:
                conversation.state = "teaching"
        return await view(material_id)
