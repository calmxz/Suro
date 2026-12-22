"""The start of a tutor conversation on one objective: its upload, its row, and its first message."""

import asyncio
import json
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select

from suro import doubting, intake, text_layer, tutor
from suro.database import Database
from suro.materials import FILE_TYPES, Claim
from suro.models import Material, Page, TutorConversation
from suro.outside import OutsideServices
from suro.tutor_events import TurnFailed
from suro.tutor_queries import index_of, next_of, objectives_of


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
    if taught is None:
        raise RuntimeError(f"The material {material.id} has no objective to teach.")
    objective, concepts = taught.objective, taught.concepts
    index = index_of(objectives, pages)
    readable = {page.number for page in pages if page.unreadable_reason is None}
    numbers = sorted({n for c in [*concepts, *taught.builds_on] for n in c.pages} & readable)
    if not numbers:
        raise TurnFailed("no_pages")
    # The conversation of a failed start is for another objective if the learner changed the
    # order since then.
    if (
        conversation is None
        or conversation.state != "not_started"
        or conversation.objective_id != objective.id
    ):
        file_id = await _upload(database, outside, material, numbers)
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
    own = sorted({n for c in concepts for n in c.pages} & readable)
    pages_to_check = doubting.PagesToCheck(
        claim.learner_id,
        material.id,
        objective.id,
        conversation.file_id,
        numbers,
        own,
        pasted_text=material.kind == "text",
    )
    first = {
        "role": "user",
        "content": tutor.first_message(
            conversation.file_id,
            numbers,
            pasted_text=material.kind == "text",
            index=index,
            objective=objective.title,
            concepts=[concept.name for concept in concepts],
            question_types=material.question_types,
            known=known_objective_id is not None,
        ),
    }
    return Opened(conversation, first, len(concepts), pages_to_check)
