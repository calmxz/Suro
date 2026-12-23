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
from functools import partial
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from suro import doubting, tutor
from suro.database import Database
from suro.handoff import History, history_of, question_open
from suro.ledger import ask
from suro.materials import Claim, end_step
from suro.models import Concept, TutorConversation, TutorTurn
from suro.outside import AiReply, OutsideServices
from suro.quiz_queries import add_turn, begin_quiz
from suro.replies import MaterialTooLong, UnusableReply, parsed
from suro.saving import Lost, save
from suro.tutor_events import (
    Emit,
    Events,
    Failed,
    Failure,
    Replied,
    TextPiece,
    TurnFailed,
    TutorEvent,
    failure_detail,
    opening_failure_detail,
)
from suro.tutor_opening import open_conversation
from suro.tutor_queries import conversation_of, has_message

log = logging.getLogger(__name__)

# Strong practice answers in a row that bring the early offer of the quiz, once for each
# objective. A trial rule: see the owner's decisions on #58.
STRONG_IN_ROW = 2


def record(conversation: TutorConversation, rating: tutor.Rating, asks: bool, count: int) -> None:
    """Code's rules after a tutor reply. The rating counts only for an open practice question."""
    # After the teaching, a reply changes nothing of code's record.
    if conversation.state == "ended":
        return
    if conversation.state == "not_started":
        conversation.state = "teaching"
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


# A message of the conversation, with what the learner sees of it.
type Turn = tuple[dict[str, Any], str | None]

# Code's rules that a reply saves with its turns, on the locked conversation.
type Rules = Callable[[AsyncSession, TutorConversation], Awaitable[None]]


def recorded(rating: tutor.Rating, fields: tutor.TutorReply, count: int) -> Rules:
    """The rules of a teaching reply: code's record of the teaching."""

    async def rules(_: AsyncSession, conversation: TutorConversation) -> None:
        record(conversation, rating, fields.asks_practice_question, count)

    return rules


@dataclass(frozen=True)
class RunningReply:
    claim: Claim
    # Each request that waits for the end of the reply: the first one, and the same one again.
    listeners: list[Events]


@dataclass(frozen=True)
class FailedReply:
    detail: str
    message_id: UUID | None


class TutorReplies:
    def __init__(self, database: Database, outside: OutsideServices, form: tutor.TutorForm):
        self.database = database
        self.outside = outside
        self.form = form
        # The replies in progress. A task with no reference can be collected before it ends.
        self.running: dict[asyncio.Task[None], RunningReply] = {}
        # The checks for doubted statements. A check is no reply: the learner's step does not
        # wait for it.
        self.checks = doubting.DoubtChecks(database, outside)
        # The last reply on each material, if it failed.
        self.failed: dict[int, FailedReply] = {}

    async def earlier(
        self, db: AsyncSession, material_id: int, message_id: UUID | None
    ) -> Events | None:
        """The end of the reply to an earlier request with this ID, saved or still in progress.

        None: no such request is saved or runs. The caller has locked the learner, so a reply that
        saves meanwhile cannot end its step, and it still counts as running.
        """
        events: Events = asyncio.Queue()
        if await has_message(db, material_id, message_id):
            events.put_nowait(Replied())
            events.put_nowait(None)
            return events
        for reply in self.running.values():
            if message_id is not None and reply.claim.message_id == message_id:
                reply.listeners.append(events)
                return events
        return None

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
        running = RunningReply(claim, [events])

        async def reply() -> None:
            event: TutorEvent = Failed(detail=words("broken"))
            try:
                event = await work(events.put_nowait)
            except TurnFailed as failed:
                event = Failed(detail=words(failed.failure))
            except Exception:
                log.exception("A tutor step on the material %d failed.", claim.material_id)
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
                    self.failed[claim.material_id] = FailedReply(event.detail, claim.message_id)
                # The view that goes with the last event must not say that Suro still writes.
                self.running.pop(task, None)
                # The last event comes after the save and the end of the step.
                for listener in running.listeners:
                    listener.put_nowait(event)
                    listener.put_nowait(None)

        self.failed.pop(claim.material_id, None)
        task = asyncio.create_task(reply())
        self.running[task] = running
        task.add_done_callback(lambda ended: self.running.pop(ended, None))
        return events

    def start(self, claim: Claim, objective_id: int) -> Events:
        return self.run(
            claim,
            lambda emit: self._start(claim, objective_id, emit),
            words=partial(failure_detail, first=True),
        )

    def answer(self, claim: Claim, text: str) -> Events:
        return self.run(
            claim,
            lambda emit: self._answer(claim, text, emit),
            words=partial(failure_detail, first=False),
        )

    def know(self, claim: Claim, objective_id: int) -> Events:
        """Opens the quiz of an objective whose teaching the learner skips. No tutor call runs."""
        return self.run(
            claim, lambda _: self._know(claim, objective_id), words=opening_failure_detail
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
        claim: Claim,
        conversation_id: int,
        history: History,
        turns: list[Turn],
        doubts: list[tutor.Doubt],
        rules: Rules,
    ) -> Replied:
        """Adds the turns at the end of the conversation, the tutor's marks, and code's rules.

        A new first message of the history is saved before them.
        The rules run in the same transaction.
        It tries again when the database fails, so that a paid reply that the learner has read
        stays. It raises TurnFailed.
        """
        start = history.position
        if history.opens:
            turns = [(history.messages[0], None), *turns]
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

        async def write() -> None:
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
                            message_id=claim.message_id if position == start else None,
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
                    if history.opens:
                        conversation.start_position = start
                    await rules(db, conversation)

        saved = await save(
            write,
            log,
            retry="Suro could not save a tutor reply. It tries again in %d s.",
            lost="Suro lost a tutor reply on the conversation %d.",
            lost_args=(conversation_id,),
        )
        if isinstance(saved, Lost):
            raise TurnFailed("broken")
        return Replied()

    async def _start(self, claim: Claim, objective_id: int, emit: Emit) -> TutorEvent:
        opened = await open_conversation(
            self.database, self.outside, self.form, claim, objective_id
        )
        conversation, first = opened.conversation, opened.first
        # The check runs beside the tutor's first call.
        self.checks.start(opened.pages_to_check)
        reply, fields = await self.call(claim, conversation, [first], "tutor", emit)
        turns: list[Turn] = [(assistant(reply), fields.message)]
        doubts = fields.doubted_statements
        rules = recorded("none", fields, opened.concept_count)
        return await self.save_reply(
            claim, conversation.id, History([first], 0, opens=True), turns, doubts, rules
        )

    async def _know(self, claim: Claim, objective_id: int) -> TutorEvent:
        """Saves the first message, so that the tutor has the pages when the learner has a gap."""
        opened = await open_conversation(
            self.database, self.outside, self.form, claim, objective_id, known=True
        )
        now = self.outside.clock.now()
        async with self.database.transaction() as db:
            conversation = await db.get_one(
                TutorConversation, opened.conversation.id, with_for_update=True
            )
            await add_turn(db, conversation.id, opened.first["content"], None, now, position=0)
            conversation.ended_because = "known"
            if not await begin_quiz(db, conversation, now):
                raise RuntimeError(f"The objective {objective_id} has no quiz question.")
        self.checks.start(opened.pages_to_check)
        return Replied()

    async def _answer(self, claim: Claim, text: str, emit: Emit) -> TutorEvent:
        async with self.database.transaction() as db:
            conversation = await conversation_of(db, claim.material_id)
            if conversation is None:
                raise RuntimeError(f"The material {claim.material_id} has no conversation.")
            history = await history_of(db, conversation, claim.started_at)
            names = (
                await db.scalars(
                    select(Concept.name)
                    .where(Concept.objective_id == conversation.objective_id)
                    .order_by(Concept.position)
                )
            ).all()
        said = tutor.learner_said(text)
        ended = conversation.state == "ended"
        position = conversation.concept_position
        # Only the rating call rates.
        rating: tutor.Rating = "none"
        turns: list[Turn]
        if question_open(conversation):
            # One call rates the answer, code chooses the move, and one call writes it.
            current = names[position]
            following = names[position + 1] if position + 1 < len(names) else None
            asked = {"role": "user", "content": [said, tutor.note(tutor.rating_note(current))]}
            rated, rating_fields = await self.call(
                claim, conversation, [*history.messages, asked], "tutor_rating", None
            )
            rating = rating_fields.rating
            moved = {
                "role": "user",
                "content": [tutor.note(tutor.move_note(rating, current, following))],
            }
            messages = [*history.messages, asked, assistant(rated), moved]
            reply, fields = await self.call(claim, conversation, messages, "tutor_move", emit)
            turns = [(asked, text), (assistant(rated), None), (moved, None)]
            doubts = [*rating_fields.doubted_statements, *fields.doubted_statements]
        else:
            # After the teaching has ended, no concept is the current one.
            note = tutor.ENDED_NOTE if ended else tutor.no_question_note(names[position])
            asked = {"role": "user", "content": [said, tutor.note(note)]}
            reply, fields = await self.call(
                claim, conversation, [*history.messages, asked], "tutor", emit
            )
            turns = [(asked, text)]
            doubts = fields.doubted_statements
        turns.append((assistant(reply), fields.message))
        rules = recorded(rating, fields, len(names))
        return await self.save_reply(claim, conversation.id, history, turns, doubts, rules)
