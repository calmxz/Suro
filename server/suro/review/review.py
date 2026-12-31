"""The learner reviews the objectives before the teaching starts.

The learner accepts Suro's order with the start of the teaching, or changes the order, removes an
objective, asks Suro for a change, prefers some types of practice question, or goes straight to a
quiz. The review closes at the first turn of a teaching or a quiz: see ADR 0020. After it, the
learner can still skip the teaching of the next objective: see ADR 0022.
"""

from typing import Any

from fastapi import BackgroundTasks, FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from suro.database import Database
from suro.material.material_view import MaterialView, material_view, material_view_in
from suro.material.materials import (
    Claim,
    Problem,
    claim_step,
    step_held,
)
from suro.models import Learner, Material
from suro.outside import OutsideServices
from suro.quiz.quiz_queries import has_quiz
from suro.replies import Text
from suro.review.changing import run_change
from suro.teaching import teaching_reply
from suro.teaching.teaching import (
    BUSY,
    NO_QUESTION,
    MessageId,
    check_text,
    events_of,
    objective_to_open,
    ready_material,
)
from suro.teaching.teaching_view import TeachingView, teaching_view
from suro.tutor.tutor import PRACTICE_TYPE_WORDS, PracticeType
from suro.tutor.tutor_events import Events, Failed
from suro.tutor.tutor_queries import ObjectiveConcepts, conversation_of, objectives_of
from suro.tutor.tutor_reply import TutorReplies

CLOSED = "The teaching of this material has started, so its objectives cannot change any more."
OTHER_OBJECTIVES = "The objectives of this material changed meanwhile. Reload the page."
LAST_OBJECTIVE = "This is the last objective that Suro can teach, so it cannot be removed."
NOT_NEXT = "Suro can open the quiz of the next objective only."
REMOVED = "You removed this objective. Put it back first."
QUIZ_USED_UP = "It can open a quiz again on"
CHANGE_USED_UP = "It can change the objectives again on"


class ObjectiveOrder(BaseModel):
    # Every objective of the material once, also the removed ones.
    objective_ids: list[int]


class RemovedObjective(BaseModel):
    objective_id: int
    # False puts the objective back.
    removed: bool


class KnownObjective(BaseModel):
    objective_id: int


class PreferredTypes(BaseModel):
    types: list[PracticeType]


class RequestedChange(BaseModel):
    text: Text


async def check_open(
    db: AsyncSession, outside: OutsideServices, learner: Learner, material_id: int
) -> None:
    """Refuses when the review is not open."""
    if await conversation_of(db, material_id) is not None:
        raise HTTPException(409, CLOSED)
    # A start or a change that runs reads the objectives as they were.
    if step_held(learner, outside.clock.now()):
        raise HTTPException(409, BUSY)


async def open_review(
    db: AsyncSession, outside: OutsideServices, material_id: int
) -> tuple[Learner, Material]:
    """The learner, locked, and the material. Refuses when the review is not open."""
    learner, material = await ready_material(db, material_id)
    await check_open(db, outside, learner, material_id)
    return learner, material


def with_id(entries: list[ObjectiveConcepts], objective_id: int) -> ObjectiveConcepts:
    entry = next((e for e in entries if e.objective.id == objective_id), None)
    if entry is None:
        raise HTTPException(409, OTHER_OBJECTIVES)
    return entry


def add_review_routes(
    app: FastAPI, database: Database, outside: OutsideServices, replies: TutorReplies
) -> None:
    refusals: dict[int | str, dict[str, Any]] = {
        status: {"model": Problem} for status in (404, 409)
    }

    async def view(material_id: int) -> MaterialView:
        return await material_view(database, outside.clock, material_id)

    @app.post(
        "/api/materials/{material_id}/objectives/order",
        operation_id="orderObjectives",
        responses=refusals,
    )
    async def order_objectives(material_id: int, body: ObjectiveOrder) -> MaterialView:
        """The learner's order. Suro allows an objective before one that it builds on."""
        async with database.transaction() as db:
            await open_review(db, outside, material_id)
            objectives = {e.objective.id: e.objective for e in await objectives_of(db, material_id)}
            if sorted(body.objective_ids) != sorted(objectives):
                raise HTTPException(409, OTHER_OBJECTIVES)
            for position, objective_id in enumerate(body.objective_ids):
                objectives[objective_id].position = position
        return await view(material_id)

    @app.post(
        "/api/materials/{material_id}/objectives/removed",
        operation_id="removeObjective",
        responses=refusals,
    )
    async def remove_objective(material_id: int, body: RemovedObjective) -> MaterialView:
        """The learner removes an objective, or puts it back."""
        async with database.transaction() as db:
            await open_review(db, outside, material_id)
            entries = await objectives_of(db, material_id)
            entry = with_id(entries, body.objective_id)
            entry.objective.removed = body.removed
            # The refusal rolls back the transaction, with the line above.
            if not any(e.teachable for e in entries):
                raise HTTPException(409, LAST_OBJECTIVE)
        return await view(material_id)

    @app.post(
        "/api/materials/{material_id}/objectives/question-types",
        operation_id="preferQuestionTypes",
        responses=refusals,
    )
    async def prefer_question_types(material_id: int, body: PreferredTypes) -> MaterialView:
        """The types of practice question that the learner prefers. No quiz question changes."""
        async with database.transaction() as db:
            _, material = await open_review(db, outside, material_id)
            material.question_types = [t for t in PRACTICE_TYPE_WORDS if t in body.types]
        return await view(material_id)

    @app.post(
        "/api/materials/{material_id}/objectives/change",
        status_code=202,
        operation_id="changeObjectives",
        responses={status: {"model": Problem} for status in (400, 404, 409, 413, 429)},
    )
    async def change_objectives(
        material_id: int,
        body: RequestedChange,
        tasks: BackgroundTasks,
        message_id: MessageId = None,
    ) -> MaterialView:
        """Suro writes the objectives again by the learner's request, only from the material."""
        # Before any AI call, and before the database.
        check_text(body.text)
        now = outside.clock.now()
        async with database.transaction() as db:
            learner, material = await ready_material(db, material_id)
            if message_id in material.change_message_ids:
                # The same request again: it runs, or it has ended.
                return await material_view_in(db, now, material_id)
            await check_open(db, outside, learner, material_id)
            await claim_step(db, learner, now, used_up=CHANGE_USED_UP, busy=BUSY)
            material.step_started_at = now
            material.change_state, material.change_reason = "running", None
            if message_id is not None:
                material.change_message_ids = [*material.change_message_ids, message_id]
            # Before the commit: after it, a read that fails would leave a step that nothing ends.
            shown = await material_view_in(db, now, material_id)
        claim = Claim(learner.id, material_id, now)
        tasks.add_task(run_change, database, outside, claim, body.text)
        return shown

    @replies.claiming()
    async def claim_known(material_id: int, body: KnownObjective) -> Events:
        now = outside.clock.now()
        async with database.transaction() as db:
            learner, _ = await ready_material(db, material_id)
            entry = with_id(await objectives_of(db, material_id), body.objective_id)
            if entry.objective.removed:
                raise HTTPException(409, REMOVED)
            if (
                await conversation_of(db, material_id) is not None
                and (await objective_to_open(db, material_id, now)).id != body.objective_id
            ):
                raise HTTPException(409, NOT_NEXT)
            if not await has_quiz(db, body.objective_id):
                raise HTTPException(409, NO_QUESTION)
            await claim_step(db, learner, now, used_up=QUIZ_USED_UP, busy=BUSY)
        # After the transaction: the task must not start inside it.
        return teaching_reply.know(replies, Claim(learner.id, material_id, now), body.objective_id)

    @app.post(
        "/api/materials/{material_id}/objectives/know",
        operation_id="knowObjective",
        responses={status: {"model": Problem} for status in (404, 409, 429, 503)},
    )
    async def know_objective(material_id: int, body: KnownObjective) -> TeachingView:
        """The learner knows an objective: its quiz opens with no teaching.

        At the review, this is any objective. Between two objectives, it is the next one. It
        changes no record: only a verdict does.
        """
        events = await claim_known(material_id, body)
        failed = [event async for event in events_of(events) if isinstance(event, Failed)]
        if failed:
            raise HTTPException(503, failed[0].detail)
        return await teaching_view(database, replies, outside.clock, material_id)
