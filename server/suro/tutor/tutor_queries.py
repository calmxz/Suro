"""What the tutor reads of a material: its conversation, its objectives, and its index."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal
from uuid import UUID

from sqlalchemy import Nullable, Row, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from suro.material.reading_questions import AnsweredPage
from suro.models import (
    BuildsOn,
    Concept,
    Objective,
    Page,
    TutorConversation,
    TutorTurn,
)
from suro.tutor import tutor

# What str.strip() removes, for the same check in the database.
WHITE_SPACE = "".join(filter(str.isspace, map(chr, range(0x3001))))


@dataclass
class ObjectiveConcepts:
    """An objective, its concepts in order, and the concepts of others that it builds on."""

    objective: Objective
    concepts: list[Concept] = field(default_factory=list)
    builds_on: list[Concept] = field(default_factory=list)

    @property
    def teachable(self) -> bool:
        """It has concepts, and the learner did not remove it."""
        return bool(self.concepts) and not self.objective.removed


async def unreadable_pages(db: AsyncSession, material_id: int) -> set[int]:
    """The numbers of the pages that Suro could not read."""
    return set(
        await db.scalars(
            select(Page.number).where(
                Page.material_id == material_id, Page.unreadable_reason.is_not(None)
            )
        )
    )


async def has_readable_pages(db: AsyncSession, material_id: int) -> bool:
    """Whether a page is `readable`, as PageText says. The database stops at the first one."""
    readable = exists().where(
        Page.material_id == material_id,
        Page.unreadable_reason.is_(None),
        or_(Page.read_from == "picture", func.btrim(Page.text, WHITE_SPACE) != ""),
    )
    return bool(await db.scalar(select(readable)))


async def scans_of(db: AsyncSession, material_id: int) -> list[int]:
    """The numbers of the pages that a model reads only from an image."""
    return list(
        await db.scalars(
            select(Page.number)
            .where(
                Page.material_id == material_id,
                Page.unreadable_reason.is_(None),
                Page.read_from != "text",
            )
            .order_by(Page.number)
        )
    )


def speaker(role: str, shown_as: str | None) -> Literal["learner", "tutor"]:
    """Whose words the learner sees in a turn. Code also adds user turns, shown as the tutor's."""
    return "learner" if role == "user" and shown_as in (None, "quiz_answer") else "tutor"


def concept_taught(conversation: TutorConversation, concepts: Sequence[Concept]) -> Concept:
    """The concept that the tutor teaches now: the one of "Try again", or the next in the order."""
    if conversation.gap_concept_id is not None:
        return next(c for c in concepts if c.id == conversation.gap_concept_id)
    return concepts[conversation.concept_position]


async def conversation_of(
    db: AsyncSession, material_id: int, *, lock: bool = False
) -> TutorConversation | None:
    """The conversation that the learner is in: the newest one that started.

    While the learner works on a gap, or on a concept of "Try again", it is the conversation of that
    concept, which can be of an earlier objective. In the final assessment, it is the one of the
    objective that the questions are about.
    """
    query = (
        select(TutorConversation)
        .where(
            TutorConversation.material_id == material_id, TutorConversation.state != "not_started"
        )
        .order_by(
            (TutorConversation.state == "assessment").desc(),
            TutorConversation.gap_concept_id.is_not(None).desc(),
            TutorConversation.id.desc(),
        )
        .limit(1)
    )
    return await db.scalar(query.with_for_update() if lock else query)


async def has_message(db: AsyncSession, material_id: int, message_id: UUID | None) -> bool:
    """Suro saved the request with this ID already, so it does nothing more for it."""
    if message_id is None:
        return False
    query = (
        select(TutorTurn.message_id)
        .join(TutorConversation, TutorConversation.id == TutorTurn.conversation_id)
        .where(TutorConversation.material_id == material_id, TutorTurn.message_id == message_id)
    )
    return await db.scalar(query) is not None


async def objectives_of(db: AsyncSession, material_id: int) -> list[ObjectiveConcepts]:
    """The objectives of the material in order, also those with no concepts."""
    # ty cannot read the type of a select with Nullable(<a class>), so the rows need one.
    rows: Sequence[Row[Objective, Concept | None]] = (
        await db.execute(
            select(Objective, Nullable(Concept))
            .outerjoin(Concept, Concept.objective_id == Objective.id)
            .where(Objective.material_id == material_id)
            .order_by(Objective.position, Concept.position)
        )
    ).all()
    objectives: dict[int, ObjectiveConcepts] = {}
    for objective, concept in rows:
        entry = objectives.setdefault(objective.id, ObjectiveConcepts(objective))
        if concept is not None:
            entry.concepts.append(concept)
    links = (
        await db.execute(
            select(BuildsOn.objective_id, Concept)
            .join(Concept, Concept.id == BuildsOn.concept_id)
            .join(Objective, Objective.id == BuildsOn.objective_id)
            .where(Objective.material_id == material_id)
        )
    ).all()
    for objective_id, concept in links:
        objectives[objective_id].builds_on.append(concept)
    return list(objectives.values())


async def next_of(
    db: AsyncSession, material_id: int, objectives: list[ObjectiveConcepts]
) -> ObjectiveConcepts | None:
    """The first objective in the learner's order that Suro can teach and that did not start.

    Between two objectives, each one that started has had its quiz: see objective_over.
    """
    started = set(
        await db.scalars(
            select(TutorConversation.objective_id).where(
                TutorConversation.material_id == material_id,
                TutorConversation.state != "not_started",
            )
        )
    )
    return next((e for e in objectives if e.teachable and e.objective.id not in started), None)


def index_of(objectives: list[ObjectiveConcepts], pages: list[AnsweredPage]) -> str:
    """The index of the material, from the reading check and the split."""
    return tutor.index_text(
        [
            tutor.IndexPage(
                page.number, page.line, page.names, page.terms, page.dates, page.numbers
            )
            for page in pages
            if page.unreadable_reason is None and page.line
        ],
        [
            tutor.IndexObjective(
                entry.objective.title,
                [
                    tutor.IndexConcept(concept.name, concept.pages, concept.quote)
                    for concept in entry.concepts
                ],
                sorted(concept.name for concept in entry.builds_on),
            )
            for entry in objectives
        ],
    )
