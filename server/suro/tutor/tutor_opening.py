"""The start of a tutor conversation on one objective: its upload, its row, and its first message."""

import asyncio
import json
from dataclasses import dataclass
from typing import Any, LiteralString

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from suro.database import Database
from suro.doubt import doubting
from suro.material import intake, text_layer
from suro.material.material_reading import FILE_TYPES
from suro.material.materials import Claim
from suro.models import Concept, Material, Page, TutorConversation, TutorTurn
from suro.outside import OutsideServices
from suro.prompt_text import as_json
from suro.tutor import tutor
from suro.tutor.tutor_events import TurnFailed
from suro.tutor.tutor_queries import ObjectiveConcepts, index_of, objectives_of, scans_of


@dataclass(frozen=True)
class Reading:
    """What the first message on an objective holds, at its start and again after a pause."""

    material: Material
    taught: ObjectiveConcepts
    index: str
    # The pages of the objective and of the concepts that it builds on, in the order of the file.
    numbers: list[int]
    # The pages of the objective's own concepts.
    own: list[int]
    # The pages of the material that the model reads only from an image.
    scans: list[int]
    # Quotes for the learner's language, or nothing: see ADR 0021.
    quotes: str

    @property
    def pages_text(self) -> str:
        """What each call that reads the file of the conversation says about its pages."""
        return tutor.pages_of_the_file(
            self.numbers, pasted_text=self.material.kind == "text", scans=self.scans
        )

    def first_message(self, file_id: str, ending: str) -> dict[str, Any]:
        """The user message: the pages, the index, the instructions, their ending, and the quotes."""
        return {
            "role": "user",
            "content": tutor.first_message(
                file_id,
                self.pages_text,
                index=self.index,
                objective=self.taught.objective.title,
                concepts=[concept.name for concept in self.taught.concepts],
                question_types=self.material.question_types,
                ending=ending + self.quotes,
            ),
        }


async def reading_of(
    db: AsyncSession,
    material: Material,
    objectives: list[ObjectiveConcepts],
    taught: ObjectiveConcepts,
) -> Reading:
    """The pages, the index, and the quotes for this objective.

    The pages and the index stay the same once the review is closed.
    """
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
    return Reading(
        material,
        taught,
        index_of(objectives, pages),
        sorted(own | before),
        sorted(own),
        await scans_of(db, material.id),
        await language_quotes(db, material.id),
    )


@dataclass(frozen=True)
class Opened:
    """A conversation with no turn yet, and what its first turn needs."""

    conversation: TutorConversation
    reading: Reading
    pages_to_check: doubting.PagesToCheck

    @property
    def concepts(self) -> list[Concept]:
        return self.reading.taught.concepts

    def first(self, ending: str) -> dict[str, Any]:
        """The user message with the pages, the index, and the instructions with this ending."""
        return self.reading.first_message(self.conversation.file_id, ending)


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


async def language_quotes(db: AsyncSession, material_id: int) -> LiteralString:
    """Quotes for the learner's language, from all objectives: the end of a first message.

    The note of a gap ends with them too, when another objective started: see gap_reply.

    The learner's latest messages and quiz answers come first, the oldest first, and then the
    tutor's latest message. It is empty when the learner wrote nothing.
    """
    # A question that code shows is no message of the learner, and no reply of the tutor.
    newest_first = (
        select(TutorTurn.shown)
        .join(TutorConversation, TutorConversation.id == TutorTurn.conversation_id)
        .where(
            TutorConversation.material_id == material_id,
            TutorTurn.shown.is_not(None),
            or_(TutorTurn.shown_as.is_(None), TutorTurn.shown_as == "quiz_answer"),
        )
        .order_by(
            TutorTurn.created_at.desc(), TutorTurn.conversation_id.desc(), TutorTurn.position.desc()
        )
    )
    wrote = await db.execute(
        newest_first.add_columns(TutorTurn.shown_as)
        .where(TutorTurn.role == "user")
        .limit(tutor.SAMPLE_MESSAGES)
    )
    messages = [
        {shown_as or "learner_message": text[: tutor.SAMPLE_LENGTH]}
        for text, shown_as in wrote
        if text is not None
    ]
    if not messages:
        return ""
    messages.reverse()
    reply = await db.scalar(newest_first.where(TutorTurn.role == "assistant").limit(1))
    if reply is not None:
        messages.append({"tutor_message": reply[: tutor.SAMPLE_LENGTH]})
    return wrote_before(messages)


def wrote_before(messages: list[dict[str, str]]) -> LiteralString:
    """The words of the quotes. Each message is its kind and its text."""
    lines = (as_json(message) for message in messages)
    return tutor.WROTE_BEFORE.format(messages="\n".join(lines))


async def open_conversation(
    database: Database,
    outside: OutsideServices,
    form: tutor.TutorForm,
    claim: Claim,
    objective_id: int,
) -> Opened:
    """Opens the conversation on the objective, which the route chose with the claim.

    It raises TurnFailed.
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
        taught = next(e for e in objectives if e.objective.id == objective_id)
        reading = await reading_of(db, material, objectives, taught)
    objective = taught.objective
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
        reading.pages_text,
        reading.own,
    )
    return Opened(conversation, reading, pages_to_check)
