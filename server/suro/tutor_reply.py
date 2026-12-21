"""One reply of the tutor: its AI calls, the save of its turns, and code's record.

Each reply runs in its own task, which makes the AI calls, saves the turns and code's record,
and ends the learner's step. The response only passes its events on, so a learner who leaves
the page does not stop a paid reply: Suro saves it.
"""

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from functools import partial
from typing import Any, cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from suro import doubting, intake, text_layer, tutor
from suro.database import Database
from suro.ledger import ask
from suro.materials import FILE_TYPES, end_step
from suro.models import Concept, Material, Page, TutorConversation, TutorTurn
from suro.outside import AiReply, OutsideServices
from suro.replies import MaterialTooLong, UnusableReply, parsed
from suro.saving import Lost, save
from suro.tutor_events import (
    Emit,
    Events,
    Failed,
    Failure,
    Replied,
    TeachingState,
    TextPiece,
    TurnFailed,
    TutorEvent,
    failure_detail,
)
from suro.tutor_queries import conversation_of, index_of, objectives_of

log = logging.getLogger(__name__)

# Strong practice answers in a row that bring the early offer of the quiz, once for each
# objective. A trial rule: see the owner's decisions on #58.
STRONG_IN_ROW = 2


@dataclass(frozen=True)
class Claim:
    """A learner's step that a request claimed: one tutor reply."""

    learner_id: int
    material_id: int
    started_at: datetime


def record(conversation: TutorConversation, rating: tutor.Rating, asks: bool, count: int) -> None:
    """Code's rules after a tutor reply. The rating counts only for an open practice question."""
    # After the teaching, a reply changes nothing of code's record.
    if conversation.state == "ended":
        return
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
    if conversation.concept_position >= count:
        conversation.state, conversation.ended_because = "ended", "all_taught"
    elif conversation.strong_in_row >= STRONG_IN_ROW and not conversation.offered_quiz:
        conversation.state, conversation.offered_quiz = "offer_open", True


def assistant(reply: AiReply) -> dict[str, Any]:
    return {"role": "assistant", "content": reply.content}


async def history_of(db: AsyncSession, conversation_id: int) -> list[dict[str, Any]]:
    """The messages of the conversation so far, as the next request sends them."""
    return [
        {"role": role, "content": json.loads(content)}
        for role, content in (
            await db.execute(
                select(TutorTurn.role, TutorTurn.content)
                .where(TutorTurn.conversation_id == conversation_id)
                .order_by(TutorTurn.position)
            )
        ).all()
    ]


# A message of the conversation, with what the learner sees of it.
type Turn = tuple[dict[str, Any], str | None]

# Code's rules that a reply saves with its turns, on the locked conversation.
type Rules = Callable[[AsyncSession, TutorConversation], Awaitable[None]]


def recorded(rating: tutor.Rating, fields: tutor.TutorReply, count: int) -> Rules:
    """The rules of a teaching reply: code's record of the teaching."""

    async def rules(_: AsyncSession, conversation: TutorConversation) -> None:
        record(conversation, rating, fields.asks_practice_question, count)

    return rules


class TutorReplies:
    def __init__(self, database: Database, outside: OutsideServices, form: tutor.TutorForm):
        self.database = database
        self.outside = outside
        self.form = form
        # The replies in progress, with their material. A task with no reference can be
        # collected before it ends.
        self.running: dict[asyncio.Task[None], int] = {}
        # The words of the last reply on each material, if it failed.
        self.failed: dict[int, str] = {}

    def run(
        self,
        claim: Claim,
        work: Callable[[Emit], Awaitable[TutorEvent]],
        *,
        words: Callable[[Failure], str],
    ) -> Events:
        """Starts a tutor reply in its own task, and returns the queue of its events.

        Words give the words of a failure.
        """
        events: Events = asyncio.Queue()

        async def reply() -> None:
            event: TutorEvent = Failed(detail=words("broken"))
            try:
                event = await work(events.put_nowait)
            except TurnFailed as failed:
                event = Failed(detail=words(failed.failure))
            except Exception:
                log.exception("A tutor reply on the material %d failed.", claim.material_id)
            finally:

                async def write() -> None:
                    async with self.database.transaction() as db:
                        await end_step(db, claim.learner_id, claim.started_at)

                await save(
                    write,
                    log,
                    retry="Suro could not end the step of a tutor reply. It tries again in %d s.",
                    lost="The step of a tutor reply did not end. It expires by itself.",
                )
                if isinstance(event, Failed):
                    self.failed[claim.material_id] = event.detail
                # The last event comes after the save and the end of the step.
                events.put_nowait(event)
                events.put_nowait(None)

        self.failed.pop(claim.material_id, None)
        task = asyncio.create_task(reply())
        self.running[task] = claim.material_id
        task.add_done_callback(self.running.pop)
        return events

    def start(self, claim: Claim) -> Events:
        return self.run(
            claim, lambda emit: self._start(claim, emit), words=partial(failure_detail, first=True)
        )

    def answer(self, claim: Claim, text: str) -> Events:
        return self.run(
            claim,
            lambda emit: self._answer(claim, text, emit),
            words=partial(failure_detail, first=False),
        )

    async def call(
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
        try:
            # A pause of the advisor is not a finished reply either.
            fields = parsed(reply, job, tutor.TutorReply)
        except MaterialTooLong:
            raise TurnFailed("too_long") from None
        except UnusableReply:
            log.warning("A tutor reply on the material %d is not valid.", claim.material_id)
            raise TurnFailed("broken") from None
        # A reply for the learner with no words would leave the learner with nothing to read.
        if emit is not None and not fields.message.strip():
            raise TurnFailed("broken")
        return reply, fields

    async def save_reply(
        self,
        conversation_id: int,
        start: int,
        turns: list[Turn],
        doubts: list[tutor.Doubt],
        rules: Rules,
    ) -> Replied:
        """Adds the turns at the end of the conversation, the tutor's marks, and code's rules.

        The rules run in the same transaction. The learner gets the shown text of the last turn. It tries again when the database fails, so that a paid
        reply that the learner has read stays. It raises TurnFailed.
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

        async def write() -> Replied:
            now = self.outside.clock.now()
            async with self.database.transaction() as db:
                conversation = await db.get_one(
                    TutorConversation, conversation_id, with_for_update=True
                )
                saved = await db.get(TutorTurn, (conversation_id, start))
                # A commit can succeed and still report a failure. Then the turns and the rules
                # are saved already, and only once.
                if saved is None or saved.content != contents[0]:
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
                    db.add_all(
                        doubting.statements(
                            conversation.material_id,
                            conversation.objective_id,
                            "tutor",
                            doubts,
                            now,
                        )
                    )
                    await rules(db, conversation)
                state = cast("TeachingState", conversation.state)
            # A reply lands in the quiz only after it is over: the reply after the last try.
            return Replied(
                message=turns[-1][1] or "", state="results" if state == "quiz" else state
            )

        replied = await save(
            write,
            log,
            retry="Suro could not save a tutor reply. It tries again in %d s.",
            lost="Suro lost a tutor reply on the conversation %d.",
            lost_args=(conversation_id,),
        )
        if isinstance(replied, Lost):
            raise TurnFailed("broken")
        return replied

    async def _upload(self, material: Material, numbers: list[int]) -> str:
        """Uploads the real pages that a conversation reads, cut from Suro's own copy."""
        suffix, media_type = FILE_TYPES[material.kind]
        if material.kind == "text":
            # Only the text of the pages that the file holds, and the transaction ends first.
            async with self.database.transaction() as db:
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
            copy = await self.outside.storage.load(material.copy_path)
            data = await text_layer.cut_pdf(copy, numbers)
        name = f"material-{material.id}-pages.{suffix}"
        return await self.outside.ai.upload(name, data, media_type)

    async def _start(self, claim: Claim, emit: Emit) -> TutorEvent:
        async with self.database.transaction() as db:
            material = await db.get_one(Material, claim.material_id)
            conversation = await conversation_of(db, material.id)
            objectives = await objectives_of(db, material.id)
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
        # The first objective that has concepts.
        taught = next(entry for entry in objectives if entry.concepts)
        objective, concepts = taught.objective, taught.concepts
        index = index_of(objectives, pages)
        readable = {page.number for page in pages if page.unreadable_reason is None}
        numbers = sorted({n for c in [*concepts, *taught.builds_on] for n in c.pages} & readable)
        if not numbers:
            raise TurnFailed("no_pages")
        if conversation is None:
            file_id = await self._upload(material, numbers)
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
        await doubting.check(self.database, self.outside, pages_to_check)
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
        reply, fields = await self.call(claim, conversation, [first], "tutor", emit)
        turns = [(first, None), (assistant(reply), fields.message)]
        doubts = fields.doubted_statements
        rules = recorded("none", fields, len(concepts))
        return await self.save_reply(conversation.id, 0, turns, doubts, rules)

    async def _answer(self, claim: Claim, text: str, emit: Emit) -> TutorEvent:
        async with self.database.transaction() as db:
            conversation = await conversation_of(db, claim.material_id)
            if conversation is None:
                raise RuntimeError(f"The material {claim.material_id} has no conversation.")
            history = await history_of(db, conversation.id)
            names = (
                await db.scalars(
                    select(Concept.name)
                    .where(Concept.objective_id == conversation.objective_id)
                    .order_by(Concept.position)
                )
            ).all()
        if conversation.state == "ended":
            # The teaching has ended, so no concept is the current one. One call, also in the
            # two-call form.
            said = tutor.learner_said(text)
            asked = {"role": "user", "content": [said, tutor.note(tutor.ENDED_NOTE)]}
            reply, fields = await self.call(claim, conversation, [*history, asked], "tutor", emit)
            turns: list[Turn] = [(asked, text), (assistant(reply), fields.message)]
            return await self.save_reply(
                conversation.id,
                len(history),
                turns,
                fields.doubted_statements,
                recorded("none", fields, len(names)),
            )
        turns, rating, fields, doubts = await self.exchange(
            claim, conversation, history, names, text, emit, two_calls=conversation.two_calls
        )
        rules = recorded(rating, fields, len(names))
        return await self.save_reply(conversation.id, len(history), turns, doubts, rules)

    async def exchange(
        self,
        claim: Claim,
        conversation: TutorConversation,
        history: list[dict[str, Any]],
        names: Sequence[str],
        text: str,
        emit: Emit,
        *,
        two_calls: bool,
    ) -> tuple[list[Turn], tutor.Rating, tutor.TutorReply, list[tutor.Doubt]]:
        """The calls that answer a learner message during the teaching. It saves nothing.

        It returns the new turns, the rating that code follows, the fields of the reply for
        the learner, and the tutor's marks. It raises TurnFailed.
        """
        said = tutor.learner_said(text)
        position = conversation.concept_position
        current = names[position]
        following = names[position + 1] if position + 1 < len(names) else None
        turns: list[Turn]
        if two_calls and conversation.practice_open:
            asked = {"role": "user", "content": [said, tutor.note(tutor.rating_note(current))]}
            rated, rating_fields = await self.call(
                claim, conversation, [*history, asked], "tutor_rating", None
            )
            rating = rating_fields.rating
            moved = {
                "role": "user",
                "content": [tutor.note(tutor.move_note(rating, current, following))],
            }
            messages = [*history, asked, assistant(rated), moved]
            reply, fields = await self.call(claim, conversation, messages, "tutor_move", emit)
            turns = [(asked, text), (assistant(rated), None), (moved, None)]
            doubts = [*rating_fields.doubted_statements, *fields.doubted_statements]
        else:
            note = tutor.one_call_note(current, following, conversation.practice_open)
            asked = {"role": "user", "content": [said, tutor.note(note)]}
            reply, fields = await self.call(claim, conversation, [*history, asked], "tutor", emit)
            rating = fields.rating
            turns = [(asked, text)]
            doubts = fields.doubted_statements
        turns.append((assistant(reply), fields.message))
        return turns, rating, fields, doubts
