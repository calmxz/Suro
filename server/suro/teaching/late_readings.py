"""From when Suro uses an answer on a reading that the learner gives during the session."""

from typing import Literal

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from suro.material.reading_questions import ReadingQuestion
from suro.tutor.tutor_queries import next_of, objectives_of

# An objective that started keeps the index of its first message until a pause: see handoff.py.
LateReadings = Literal["next_objective", "after_pause"]


async def late_readings_of(db: AsyncSession, material_id: int) -> LateReadings | None:
    """None: Suro has no question on a reading of this material."""
    if not await db.scalar(select(exists().where(ReadingQuestion.material_id == material_id))):
        return None
    following = await next_of(db, material_id, await objectives_of(db, material_id))
    return "after_pause" if following is None else "next_objective"
