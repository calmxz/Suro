"""The objectives as the learner reviews them before the teaching starts."""

from typing import Literal

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from suro.models import Concept, Material, Objective, QuizQuestion
from suro.replies import Failure
from suro.tutor_queries import ObjectiveConcepts, objectives_of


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

    state: Literal["running", "changed", "declined", Failure]
    # For "declined": why, in one sentence. None when Suro has no words for the learner.
    reason: str | None


def change_view(material: Material, *, expired: bool) -> ChangeView | None:
    """The request, and its result. A request whose step expired was lost with its server."""
    if material.change_state is None:
        return None
    lost = expired and material.change_state == "running"
    state = "broken" if lost else material.change_state
    return ChangeView.model_validate({"state": state, "reason": material.change_reason})


def titles_built_on(
    entry: ObjectiveConcepts, others: list[Objective], *, removed: bool
) -> list[str]:
    """The titles of these objectives that hold a concept that the objective builds on."""
    needed = {concept.objective_id for concept in entry.builds_on}
    return [o.title for o in others if o.id in needed and o.removed == removed]


async def review_objectives(db: AsyncSession, material_id: int) -> list[ObjectiveView]:
    entries = await objectives_of(db, material_id)
    with_question = set(
        await db.scalars(
            select(Concept.objective_id)
            .join(QuizQuestion, QuizQuestion.concept_id == Concept.id)
            .join(Objective, Objective.id == Concept.objective_id)
            .where(Objective.material_id == material_id)
        )
    )
    objectives = [entry.objective for entry in entries]
    views = []
    for place, entry in enumerate(entries):
        objective = entry.objective
        kept = not objective.removed
        others = [o for o in objectives if o.id != objective.id]
        views.append(
            ObjectiveView(
                id=objective.id,
                title=objective.title,
                removed=objective.removed,
                concepts=[ConceptView(name=concept.name) for concept in entry.concepts],
                builds_on_later=titles_built_on(entry, objectives[place + 1 :], removed=False)
                if kept
                else [],
                builds_on_removed=titles_built_on(entry, others, removed=True) if kept else [],
                can_quiz=kept and objective.id in with_question,
            )
        )
    return views
