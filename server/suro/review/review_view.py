"""The objectives as the learner reviews them before the teaching starts."""

from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from suro.models import ChangeState, Concept, Material, Objective, QuizQuestion
from suro.tutor.tutor_queries import objectives_of


class ConceptView(BaseModel):
    name: str


class ObjectiveView(BaseModel):
    id: int
    title: str
    # The learner removed it: Suro does not teach or check its concepts.
    removed: bool
    concepts: list[ConceptView]
    # The titles of the objectives that this one builds on and that come later in the learner's
    # order, and of those that the learner removed. Both are empty for a removed objective.
    builds_on_later: list[str]
    builds_on_removed: list[str]
    # The learner can go straight to its quiz.
    can_quiz: bool


class ChangeView(BaseModel):
    """The learner's last request to change the objectives."""

    state: ChangeState
    # The ID of each request so far, so that the screen can look for a lost one.
    message_ids: list[UUID]
    # For "declined": why, in one sentence. None when Suro has no words for the learner.
    reason: str | None


def change_view(material: Material, *, expired: bool) -> ChangeView | None:
    """The request, and its result. A request whose step expired was lost with its server."""
    if material.change_state is None:
        return None
    lost = expired and material.change_state == "running"
    return ChangeView(
        state="broken" if lost else material.change_state,
        message_ids=material.change_message_ids,
        reason=material.change_reason,
    )


async def review_objectives(db: AsyncSession, material_id: int) -> list[ObjectiveView]:
    entries = await objectives_of(db, material_id)
    with_question = set(
        await db.scalars(
            select(Concept.objective_id)
            .join(QuizQuestion, QuizQuestion.concept_id == Concept.id)
            .join(Objective, Objective.id == Concept.objective_id)
            .where(Objective.material_id == material_id, ~Concept.unavailable)
        )
    )
    objectives = [entry.objective for entry in entries]
    views = []
    for place, entry in enumerate(entries):
        objective = entry.objective
        # The objectives with a concept that this one builds on.
        needed = set() if objective.removed else {c.objective_id for c in entry.builds_on}
        views.append(
            ObjectiveView(
                id=objective.id,
                title=objective.title,
                removed=objective.removed,
                concepts=[ConceptView(name=concept.name) for concept in entry.concepts],
                builds_on_later=[
                    o.title for o in objectives[place + 1 :] if o.id in needed and not o.removed
                ],
                builds_on_removed=[o.title for o in objectives if o.id in needed and o.removed],
                can_quiz=not objective.removed and objective.id in with_question,
            )
        )
    return views
