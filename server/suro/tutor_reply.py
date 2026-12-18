"""One reply of the tutor: its AI calls, the save of its turns, and code's record.

Each reply runs in its own task, which makes the AI calls, saves the turns and code's record,
and ends the learner's step. The response only passes its events on, so a learner who leaves
the page does not stop a paid reply: Suro saves it.
"""

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from functools import partial
from typing import Annotated, Any, Literal, cast

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from suro import intake, text_layer, tutor
from suro.database import Database
from suro.ledger import ask
from suro.materials import FILE_TYPES, end_step
from suro.models import BuildsOn, Concept, Material, Objective, Page, TutorConversation, TutorTurn
from suro.outside import TOO_LONG_STOP_REASONS, AiReply, OutsideServices

log = logging.getLogger(__name__)

# Strong practice answers in a row that bring the early offer of the quiz, once for each
# objective. A trial rule: see the owner's decisions on #58.
STRONG_IN_ROW = 2

TeachingState = Literal["not_started", "teaching", "offer_open", "ended"]
Failure = Literal["broken", "cut_off", "refused", "too_long"]

START_AGAIN = "Start again."
# Seconds between the tries to save a reply, when the database fails.
SAVE_RETRY_WAITS = (1, 2, 4)
SEND_AGAIN = "Send your message again."


class TextPiece(BaseModel):
    """The next piece of the tutor's message."""

    type: Literal["text"] = "text"
    text: str


class Replied(BaseModel):
    """The reply is saved. The message is the whole message, cleaned."""

    type: Literal["replied"] = "replied"
    message: str
    state: TeachingState


class Failed(BaseModel):
    """The reply failed. The learner app removes the text of the reply so far."""

    type: Literal["failed"] = "failed"
    detail: str


TutorEvent = Annotated[TextPiece | Replied | Failed, Field(discriminator="type")]
type Emit = Callable[[TutorEvent], None]
type Events = asyncio.Queue[TutorEvent | None]


class TurnFailed(Exception):
    def __init__(self, failure: Failure) -> None:
        super().__init__(failure)
        self.failure = failure


def failure_detail(failure: Failure, *, first: bool) -> str:
    """Words that blame neither the learner nor the material, and name no refusal category.

    First is true for the first reply, and false for a reply to a learner's message.
    """
    again = START_AGAIN if first else SEND_AGAIN
    if failure == "refused":
        if first:
            return "Suro could not start the teaching of this objective."
        return "Suro cannot reply to this message. Write it in other words."
    if failure == "cut_off":
        return f"Suro's reply grew too long and stopped. {again}"
    if failure == "too_long":
        if first:
            return "The pages of this objective are more than Suro can read at once."
        return "This conversation is too long for Suro to go on."
    return f"Suro's reply broke off. {again}"


@dataclass(frozen=True)
class Claim:
    """A learner's step that a request claimed: one tutor reply."""

    learner_id: int
    material_id: int
    started_at: datetime


def record(conversation: TutorConversation, rating: tutor.Rating, asks: bool, count: int) -> None:
    """Code's rules after a tutor reply. The rating counts only for an open practice question."""
    was_open = conversation.practice_open
    if not was_open:
        rating = "none"
    if rating == "strong":
        conversation.strong_in_row += 1
        conversation.concept_position += 1
    elif rating == "weak":
        conversation.strong_in_row = 0
    # A message that is not an answer leaves the question open.
    conversation.practice_open = asks or (was_open and rating == "none")
    if conversation.state == "ended":
        return
    if conversation.concept_position >= count:
        conversation.state, conversation.ended_because = "ended", "all_taught"
    elif conversation.strong_in_row >= STRONG_IN_ROW and not conversation.offered_quiz:
        conversation.state, conversation.offered_quiz = "offer_open", True


def assistant(reply: AiReply) -> dict[str, Any]:
    return {"role": "assistant", "content": reply.content}


async def conversation_of(
    db: AsyncSession, material_id: int, *, lock: bool = False
) -> TutorConversation | None:
    query = (
        select(TutorConversation)
        .where(TutorConversation.material_id == material_id)
        .order_by(TutorConversation.id.desc())
        .limit(1)
    )
    return await db.scalar(query.with_for_update() if lock else query)


async def first_objective(db: AsyncSession, material_id: int) -> tuple[Objective, list[Concept]]:
    """The first objective that has concepts, with its concepts in order."""
    rows = (
        await db.execute(
            select(Objective, Concept)
            .join(Concept, Concept.objective_id == Objective.id)
            .where(Objective.material_id == material_id)
            .order_by(Objective.position, Concept.position)
        )
    ).all()
    objective = rows[0][0]
    return objective, [concept for o, concept in rows if o.id == objective.id]


class TutorReplies:
    def __init__(self, database: Database, outside: OutsideServices, form: tutor.TutorForm):
        self.database = database
        self.outside = outside
        self.form = form
        # The replies in progress, with their material. A task with no reference can be
        # collected before it ends.
        self.running: dict[asyncio.Task[None], int] = {}

    def run(
        self, claim: Claim, work: Callable[[Emit], Awaitable[TutorEvent]], *, first: bool
    ) -> Events:
        """Starts a tutor reply in its own task, and returns the queue of its events."""
        events: Events = asyncio.Queue()

        async def reply() -> None:
            event: TutorEvent = Failed(detail=failure_detail("broken", first=first))
            try:
                event = await work(events.put_nowait)
            except TurnFailed as failed:
                event = Failed(detail=failure_detail(failed.failure, first=first))
            except Exception:
                log.exception("A tutor reply on the material %d failed.", claim.material_id)
            finally:
                try:
                    async with self.database.transaction() as db:
                        await end_step(db, claim.learner_id, claim.started_at)
                except Exception:
                    log.exception("The step of a tutor reply did not end. It expires by itself.")
                # The last event comes after the save and the end of the step.
                events.put_nowait(event)
                events.put_nowait(None)

        task = asyncio.create_task(reply())
        self.running[task] = claim.material_id
        task.add_done_callback(self.running.pop)
        return events

    def start(self, claim: Claim) -> Events:
        return self.run(claim, lambda emit: self._start(claim, emit), first=True)

    def answer(self, claim: Claim, text: str) -> Events:
        return self.run(claim, lambda emit: self._answer(claim, text, emit), first=False)

    async def _call(
        self,
        claim: Claim,
        conversation: TutorConversation,
        messages: list[dict[str, Any]],
        job: str,
        emit: Emit | None,
    ) -> tuple[AiReply, tutor.TutorReply]:
        """One call of the conversation. It raises TurnFailed."""
        request = tutor.request(
            job=job + ("+advisor" if conversation.advisor else ""),
            model=conversation.model,
            effort=conversation.effort,
            system=conversation.system,
            tools=json.loads(conversation.tools),
            reply_format=json.loads(conversation.reply_format),
            messages=messages,
        )
        on_text = None
        if emit is not None:
            message = tutor.MessageText()

            def on_text(piece: str) -> None:
                if new := message.feed(piece):
                    emit(TextPiece(text=new))

        reply = await ask(
            self.database,
            self.outside,
            request,
            learner_id=claim.learner_id,
            material_id=claim.material_id,
            on_text=on_text,
        )
        if reply.stop_reason == "refusal":
            raise TurnFailed("refused")
        if reply.stop_reason == "max_tokens":
            raise TurnFailed("cut_off")
        if reply.stop_reason in TOO_LONG_STOP_REASONS:
            raise TurnFailed("too_long")
        # A pause of the advisor is not a finished reply either.
        if reply.stop_reason != "end_turn":
            raise TurnFailed("broken")
        try:
            fields = tutor.reply_of(reply)
        except ValueError:
            log.warning("A tutor reply on the material %d is not valid.", claim.material_id)
            raise TurnFailed("broken") from None
        # A reply for the learner with no words would leave the learner with nothing to read.
        if emit is not None and not fields.message.strip():
            raise TurnFailed("broken")
        return reply, fields

    async def _save(
        self,
        conversation_id: int,
        start: int,
        turns: list[tuple[dict[str, Any], str | None]],
        fields: tutor.TutorReply,
        rating: tutor.Rating,
        concept_count: int,
    ) -> Replied:
        """Adds the turns at the end of the conversation, and applies code's rules.

        It tries again when the database fails, so that a paid reply that the learner has read
        stays. It raises TurnFailed.
        """
        try:
            # The SDK sends a request as UTF-8, which cannot hold a lone surrogate.
            for message, _ in turns:
                json.dumps(message["content"], ensure_ascii=False).encode()
        except UnicodeEncodeError:
            log.warning(
                "A tutor reply on the conversation %d has a lone surrogate.", conversation_id
            )
            raise TurnFailed("broken") from None
        contents = [json.dumps(message["content"]) for message, _ in turns]
        write = partial(
            self._write, conversation_id, start, turns, contents, fields, rating, concept_count
        )
        for wait in SAVE_RETRY_WAITS:
            try:
                return Replied(message=fields.message, state=await write())
            except Exception:
                log.warning(
                    "Suro could not save a tutor reply. It tries again in %d s.",
                    wait,
                    exc_info=True,
                )
                await asyncio.sleep(wait)
        try:
            return Replied(message=fields.message, state=await write())
        except Exception:
            log.exception("Suro lost a tutor reply on the conversation %d.", conversation_id)
            raise TurnFailed("broken") from None

    async def _write(
        self,
        conversation_id: int,
        start: int,
        turns: list[tuple[dict[str, Any], str | None]],
        contents: list[str],
        fields: tutor.TutorReply,
        rating: tutor.Rating,
        concept_count: int,
    ) -> TeachingState:
        now = self.outside.clock.now()
        async with self.database.transaction() as db:
            conversation = await db.get_one(
                TutorConversation, conversation_id, with_for_update=True
            )
            saved = await db.get(TutorTurn, (conversation_id, start))
            # A commit can succeed and still report a failure. Then the turns and the rules are
            # saved already, and only once.
            if saved is not None and saved.content == contents[0]:
                return cast("TeachingState", conversation.state)
            db.add_all(
                TutorTurn(
                    conversation_id=conversation_id,
                    position=position,
                    role=message["role"],
                    content=content,
                    shown=shown or None,
                    created_at=now,
                )
                for position, ((message, shown), content) in enumerate(
                    zip(turns, contents, strict=True), start
                )
            )
            record(conversation, rating, fields.asks_practice_question, concept_count)
            return cast("TeachingState", conversation.state)

    async def _upload(self, material: Material, numbers: list[int], texts: dict[int, str]) -> str:
        """Uploads the real pages that a conversation reads, cut from Suro's own copy."""
        suffix, media_type = FILE_TYPES[material.kind]
        if material.kind == "text":
            pages = [texts[n] for n in numbers]
            data = (await asyncio.to_thread(intake.marked_pages, pages)).encode()
        else:
            if material.copy_path is None:
                raise RuntimeError(f"The material {material.id} has no own copy.")
            copy = await self.outside.storage.load(material.copy_path)
            data = await text_layer.cut_pdf(copy, numbers)
        name = f"material-{material.id}-pages.{suffix}"
        return await self.outside.ai.upload(name, data, media_type)

    async def _start(self, claim: Claim, emit: Emit) -> TutorEvent:
        async with self.database.transaction() as db:
            material = await db.get_one(Material, claim.material_id)
            conversation = await conversation_of(db, material.id)
            objective, concepts = await first_objective(db, material.id)
            earlier = (
                await db.scalars(
                    select(Concept)
                    .join(BuildsOn, BuildsOn.concept_id == Concept.id)
                    .where(BuildsOn.objective_id == objective.id)
                )
            ).all()
            pages = (
                await db.scalars(
                    select(Page).where(Page.material_id == material.id).order_by(Page.number)
                )
            ).all()
            index = await index_of(db, material.id, list(pages))
        readable = {page.number: page.text for page in pages if page.unreadable_reason is None}
        numbers = sorted({n for c in [*concepts, *earlier] for n in c.pages} & readable.keys())
        if conversation is None:
            file_id = await self._upload(material, numbers, readable)
            async with self.database.transaction() as db:
                conversation = TutorConversation(
                    material_id=material.id,
                    objective_id=objective.id,
                    created_at=self.outside.clock.now(),
                    file_id=file_id,
                    advisor=self.form.advisor,
                    two_calls=self.form.two_calls,
                    model=tutor.MODEL,
                    effort=tutor.EFFORT,
                    system=tutor.SYSTEM,
                    tools=json.dumps([tutor.ADVISOR_TOOL] if self.form.advisor else []),
                    reply_format=json.dumps(tutor.SCHEMA),
                )
                db.add(conversation)
        first = {
            "role": "user",
            "content": tutor.first_message(
                conversation.file_id,
                numbers,
                pasted_text=material.kind == "text",
                index=index,
                objective=objective.title,
                concepts=[concept.name for concept in concepts],
            ),
        }
        reply, fields = await self._call(claim, conversation, [first], "tutor", emit)
        turns = [(first, None), (assistant(reply), fields.message)]
        return await self._save(conversation.id, 0, turns, fields, "none", len(concepts))

    async def _answer(self, claim: Claim, text: str, emit: Emit) -> TutorEvent:
        async with self.database.transaction() as db:
            conversation = await conversation_of(db, claim.material_id)
            if conversation is None:
                raise RuntimeError(f"The material {claim.material_id} has no conversation.")
            rows = (
                await db.scalars(
                    select(TutorTurn)
                    .where(TutorTurn.conversation_id == conversation.id)
                    .order_by(TutorTurn.position)
                )
            ).all()
            names = (
                await db.scalars(
                    select(Concept.name)
                    .where(Concept.objective_id == conversation.objective_id)
                    .order_by(Concept.position)
                )
            ).all()
        history = [{"role": row.role, "content": json.loads(row.content)} for row in rows]
        position = conversation.concept_position
        current = names[position]
        following = names[position + 1] if position + 1 < len(names) else None
        said = {"type": "text", "text": text}
        # Each turn with what the learner sees of it.
        turns: list[tuple[dict[str, Any], str | None]]
        if conversation.two_calls and conversation.practice_open:
            asked = {"role": "user", "content": [said, tutor.note(tutor.rating_note(current))]}
            rated, rating_fields = await self._call(
                claim, conversation, [*history, asked], "tutor_rating", None
            )
            rating = rating_fields.rating
            moved = {
                "role": "user",
                "content": [tutor.note(tutor.move_note(rating, current, following))],
            }
            messages = [*history, asked, assistant(rated), moved]
            reply, fields = await self._call(claim, conversation, messages, "tutor_move", emit)
            turns = [(asked, text), (assistant(rated), None), (moved, None)]
        else:
            note = tutor.one_call_note(current, following, conversation.practice_open)
            asked = {"role": "user", "content": [said, tutor.note(note)]}
            reply, fields = await self._call(claim, conversation, [*history, asked], "tutor", emit)
            rating = fields.rating
            turns = [(asked, text)]
        turns.append((assistant(reply), fields.message))
        return await self._save(conversation.id, len(rows), turns, fields, rating, len(names))


async def index_of(db: AsyncSession, material_id: int, pages: list[Page]) -> str:
    """The index of the material, from the reading check and the split."""
    objectives = (
        await db.scalars(
            select(Objective)
            .where(Objective.material_id == material_id)
            .order_by(Objective.position)
        )
    ).all()
    concepts = (
        await db.scalars(
            select(Concept)
            .join(Objective, Objective.id == Concept.objective_id)
            .where(Objective.material_id == material_id)
            .order_by(Concept.position)
        )
    ).all()
    links = (
        await db.execute(
            select(BuildsOn.objective_id, Concept.name)
            .join(Concept, Concept.id == BuildsOn.concept_id)
            .join(Objective, Objective.id == BuildsOn.objective_id)
            .where(Objective.material_id == material_id)
        )
    ).all()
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
                objective.title,
                [
                    tutor.IndexConcept(concept.name, concept.pages, concept.quote)
                    for concept in concepts
                    if concept.objective_id == objective.id
                ],
                sorted(name for objective_id, name in links if objective_id == objective.id),
            )
            for objective in objectives
        ],
    )
