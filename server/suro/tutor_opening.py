"""The start of a tutor conversation on one objective: its upload, its row, and its first message."""

import asyncio
import json
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from suro import doubting, intake, text_layer, tutor
from suro.database import Database
from suro.materials import FILE_TYPES, Claim
from suro.models import Material, Page, TutorConversation
from suro.outside import OutsideServices
from suro.tutor_events import TurnFailed
from suro.tutor_queries import ObjectiveConcepts, index_of, next_of, objectives_of


@dataclass(frozen=True)
class Reading:
    """What the tutor reads of the material to teach one objective."""

    material: Material
    taught: ObjectiveConcepts
    index: str
    # The pages of the objective and of the concepts that it builds on, in the order of the file.
    numbers: list[int]
    # The pages of the objective's own concepts.
    own: list[int]

    def first_message(self, file_id: str, ending: str) -> dict[str, Any]:
        """The user message with the pages, the index, and the instructions with their ending."""
        return {
            "role": "user",
            "content": tutor.first_message(
                file_id,
                self.numbers,
                pasted_text=self.material.kind == "text",
                index=self.index,
                objective=self.taught.objective.title,
                concepts=[concept.name for concept in self.taught.concepts],
                question_types=self.material.question_types,
                ending=ending,
            ),
        }


async def reading_of(
    db: AsyncSession,
    material: Material,
    objectives: list[ObjectiveConcepts],
    taught: ObjectiveConcepts,
) -> Reading:
    """The pages and the index for this objective. They stay the same once the review is closed."""
    pages = (
        await db.execute(
            select(
                Page.number,
                Page.unreadable_reason,
                Page.line,
                Page.names,
                Page.terms,
                Page.dates,
                Page.numbers,
            )
            .where(Page.material_id == material.id)
            .order_by(Page.number)
        )
    ).all()
    readable = {page.number for page in pages if page.unreadable_reason is None}
    own = {n for c in taught.concepts for n in c.pages} & readable
    before = {n for c in taught.builds_on for n in c.pages} & readable
    return Reading(material, taught, index_of(objectives, pages), sorted(own | before), sorted(own))


@dataclass(frozen=True)
class Opened:
    """A conversation with no turn yet, and what its first turn needs."""

    conversation: TutorConversation
    # The user message with the pages, the index, and the instructions.
    first: dict[str, Any]
    concept_count: int
    pages_to_check: doubting.PagesToCheck


async def _upload(
    database: Database, outside: OutsideServices, material: Material, numbers: list[int]
) -> str:
    """Uploads the real pages that a conversation reads, cut from Suro's own copy."""
    suffix, media_type = FILE_TYPES[material.kind]
    if material.kind == "text":
        # Only the text of the pages that the file holds, and the transaction ends first.
        async with database.transaction() as db:
            pages = (
                await db.scalars(
                    select(Page.text)
                    .where(Page.material_id == material.id, Page.number.in_(numbers))
                    .order_by(Page.number)
                )
            ).all()
        data = (await asyncio.to_thread(intake.marked_pages, list(pages))).encode()
    else:
        if material.copy_path is None:
            raise RuntimeError(f"The material {material.id} has no own copy.")
        copy = await outside.storage.load(material.copy_path)
        data = await text_layer.cut_pdf(copy, numbers)
    name = f"material-{material.id}-pages.{suffix}"
    return await outside.ai.upload(name, data, media_type)


async def open_conversation(
    database: Database,
    outside: OutsideServices,
    form: tutor.TutorForm,
    claim: Claim,
    *,
    known_objective_id: int | None = None,
) -> Opened:
    """Opens the conversation on the next objective in the learner's order.

    With known_objective_id, it opens on that objective, whose teaching the learner skips. It
    raises TurnFailed.
    """
    async with database.transaction() as db:
        material = await db.get_one(Material, claim.material_id)
        # A start that failed left the newest conversation with no turn.
        conversation = await db.scalar(
            select(TutorConversation)
            .where(TutorConversation.material_id == material.id)
            .order_by(TutorConversation.id.desc())
            .limit(1)
        )
        objectives = await objectives_of(db, material.id)
        if known_objective_id is None:
            taught = await next_of(db, material.id, objectives)
        else:
            taught = next(e for e in objectives if e.objective.id == known_objective_id)
        if taught is None:
            raise RuntimeError(f"The material {material.id} has no objective to teach.")
        reading = await reading_of(db, material, objectives, taught)
    objective, concepts = taught.objective, taught.concepts
    if not reading.numbers:
        raise TurnFailed("no_pages")
    # The conversation of a failed start is for another objective if the learner changed the
    # order since then.
    if (
        conversation is None
        or conversation.state != "not_started"
        or conversation.objective_id != objective.id
    ):
        file_id = await _upload(database, outside, material, reading.numbers)
        async with database.transaction() as db:
            conversation = TutorConversation(
                material_id=material.id,
                objective_id=objective.id,
                created_at=outside.clock.now(),
                file_id=file_id,
                advisor=form.advisor,
                model=tutor.MODEL,
                effort=tutor.EFFORT,
                system=tutor.SYSTEM,
                tools=json.dumps([tutor.ADVISOR_TOOL] if form.advisor else []),
                reply_format=json.dumps(tutor.SCHEMA),
            )
            db.add(conversation)
    pages_to_check = doubting.PagesToCheck(
        claim.learner_id,
        material.id,
        objective.id,
        conversation.file_id,
        reading.numbers,
        reading.own,
        pasted_text=material.kind == "text",
    )
    ending = tutor.START_NOW.format(first=concepts[0].name)
    if known_objective_id is not None:
        ending = tutor.KNOWN
    first = reading.first_message(conversation.file_id, ending)
    return Opened(conversation, first, len(concepts), pages_to_check)
