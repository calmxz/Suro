"""The choice to go on after a quiz: the objective that opens next, and the gaps it builds on."""

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from suro.models import Concept, MasteryRecord
from suro.quiz.quiz_queries import has_quiz
from suro.tutor.tutor_queries import next_of, objectives_of


class NextObjective(BaseModel):
    id: int
    title: str
    # The concepts that it builds on and that are a gap now, by name.
    builds_on_open: list[str]
    # The learner can go straight to its quiz.
    can_quiz: bool


async def next_objective(db: AsyncSession, material_id: int) -> NextObjective | None:
    """The objective that a start opens now. None after the last one."""
    entry = await next_of(db, material_id, await objectives_of(db, material_id))
    if entry is None:
        return None
    gaps = await db.scalars(
        select(Concept.name)
        .join(MasteryRecord, MasteryRecord.concept_id == Concept.id)
        .where(Concept.id.in_([c.id for c in entry.builds_on]), MasteryRecord.state == "gap")
        .where(~Concept.unavailable)
        .order_by(Concept.id)
    )
    return NextObjective(
        id=entry.objective.id,
        title=entry.objective.title,
        builds_on_open=list(gaps),
        can_quiz=await has_quiz(db, entry.objective.id),
    )
