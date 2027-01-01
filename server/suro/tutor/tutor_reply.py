"""One reply of the tutor: its task, each AI call, and the save of its turns. The replies of the
teaching are in teaching_reply, and those on a concept after the quiz in gap_reply.

Each reply runs in its own task, which makes the AI calls, saves the turns and code's record,
and ends the learner's step. The response only passes its events on, so a learner who leaves
the page does not stop a paid reply: Suro saves it.
"""

import asyncio
import json
import logging
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Literal
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from suro.database import Database
from suro.doubt import doubting
from suro.judge.judging import make_unavailable
from suro.ledger import ask
from suro.material.materials import STEP_EXPIRY, Claim, claimed_step, end_step
from suro.models import AfterRefusal, TutorConversation, TutorTurn
from suro.outside import CALL_TIME_LIMIT, AiReply, OutsideServices
from suro.replies import read
from suro.saving import Lost, save
from suro.teaching.handoff import History
from suro.tutor import tutor
from suro.tutor.tutor_events import (
    Emit,
    Events,
    Failed,
    Failure,
    Replied,
    TextPiece,
    TurnFailed,
    TutorEvent,
)
from suro.tutor.tutor_queries import has_message

log = logging.getLogger(__name__)

# The task inside `claiming`. The task of a reply gets a copy of this, but is another task.
_claimer: ContextVar[asyncio.Task[Any] | None] = ContextVar("claimer", default=None)

# After a refusal, a reply can go on with one more call, so the count of its calls has no fixed
# limit. No call starts so late that it can still run when the step expires.
LAST_CALL_AFTER = STEP_EXPIRY - CALL_TIME_LIMIT
# As long as a request waits for a free connection. A claim takes this long only when the database
# does not answer.
LONGEST_CLAIM_WAIT = timedelta(seconds=10)
NOT_NOW = "Suro cannot take this right now. Wait a minute, then try again."


def assistant(reply: AiReply) -> dict[str, Any]:
    return {"role": "assistant", "content": reply.content}


@dataclass(frozen=True)
class Turn:
    """A message of the conversation, with what the learner sees of it."""

    message: dict[str, Any]
    shown: str | None = None
    # "notice" for words of Suro's code in a user turn. None: shown as the role says.
    shown_as: Literal["notice"] | None = None


def notice(message: dict[str, Any], names: list[str]) -> Turn:
    """A user turn that tells the learner which concepts Suro could not explain, if any."""
    if not names:
        return Turn(message)
    return Turn(message, unavailable_words(names), "notice")


def unavailable_words(names: list[str]) -> str:
    """Words that blame neither the learner nor the material, and name no category."""
    *others, last = [f"\u201c{name}\u201d" for name in names]
    listed = f"{', '.join(others)} and {last}" if others else last
    return (
        f"Suro cannot explain {listed} now, so it goes on without that. You can ask for it again "
        "after the teaching."
    )


# Code's rules that a reply saves with its turns, on the locked conversation.
type Rules = Callable[[AsyncSession, TutorConversation], Awaitable[None]]


@dataclass(frozen=True)
class Said:
    """The learner's text that a reply answers."""

    text: str
    # The concept in work, whose unclear part the text names, or the open question of a new try, for
    # a side question. Neither: the text is a message to the tutor.
    unclear_concept_id: int | None = None
    try_question_id: int | None = None


@dataclass(frozen=True)
class RunningReply:
    claim: Claim
    # None: the request has no text.
    said: Said | None
    # Each request that waits for the end of the reply: the first one, and the same one again.
    listeners: list[Events]


@dataclass(frozen=True)
class FailedReply:
    detail: str
    message_id: UUID | None
    said: Said | None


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
        self._claiming = asyncio.Lock()

    @asynccontextmanager
    async def claiming(self) -> AsyncGenerator[None]:
        """Makes the claim of a step and the start of its reply one unit, so that a repeat cannot
        look for the reply in between.

        Enter it before the transaction, never inside one: whoever holds it waits for a connection.
        Never wait for an AI call or for the end of a reply inside it. It refuses a request that
        waits too long, so that one connection that hangs does not hold all of them.

        A request that fails after it claimed a step, and before its reply started, ends that step
        here. Its claim can be saved, also when the commit reported a failure.
        """
        try:
            async with asyncio.timeout(LONGEST_CLAIM_WAIT.total_seconds()):
                await self._claiming.acquire()
        except TimeoutError:
            raise HTTPException(503, NOT_NOW) from None
        token = _claimer.set(asyncio.current_task())
        claimed_step.set(None)
        try:
            yield
        # Also when the request is cancelled.
        except BaseException:
            if (step := claimed_step.get()) is not None:
                await self._end_step(*step)
            raise
        finally:
            _claimer.reset(token)
            self._claiming.release()

    async def _end_step(self, learner_id: int, started_at: datetime) -> None:
        async def write() -> None:
            async with self.database.transaction() as db:
                await end_step(db, learner_id, started_at)

        await save(
            write,
            log,
            retry="Suro could not end the step of a tutor reply. It tries again in %d s.",
            lost="The step of a tutor reply did not end. It expires by itself.",
        )

    def running_on(self, material_id: int) -> RunningReply | None:
        """The reply that Suro writes on the material now, if any."""
        return next((r for r in self.running.values() if r.claim.material_id == material_id), None)

    async def earlier(
        self, db: AsyncSession, material_id: int, message_id: UUID | None
    ) -> Events | None:
        """The end of the reply to an earlier request with this ID, saved or still in progress.

        None: no such request is saved or runs. Only for a request inside `claiming`.
        """
        # Here and not in `run`: before the claim, a failure leaves no step that nothing ends.
        if _claimer.get() is not asyncio.current_task():
            raise RuntimeError("A request looked for an earlier reply outside `claiming`.")
        events: Events = asyncio.Queue()
        # Before the saved ones: a reply saves its turns before it ends its step.
        for reply in self.running.values():
            if message_id is not None and reply.claim.message_id == message_id:
                reply.listeners.append(events)
                return events
        if await has_message(db, material_id, message_id):
            events.put_nowait(Replied())
            events.put_nowait(None)
            return events
        return None

    def run(
        self,
        claim: Claim,
        work: Callable[[Emit], Awaitable[TutorEvent]],
        *,
        words: Callable[[Failure], str],
        said: Said | None = None,
    ) -> Events:
        """Starts a tutor reply in its own task, and returns the queue of its events.

        Words give the words of a failure. Said is the learner's text, if the request has one.
        """
        events: Events = asyncio.Queue()
        running = RunningReply(claim, said, [events])

        async def reply() -> None:
            event: TutorEvent = Failed(detail=words("broken"))
            try:
                event = await work(events.put_nowait)
            except TurnFailed as failed:
                event = Failed(detail=words(failed.failure))
            except Exception:
                log.exception("A tutor step on the material %d failed.", claim.material_id)
            finally:
                await self._end_step(claim.learner_id, claim.started_at)
                if isinstance(event, Failed):
                    self.failed[claim.material_id] = FailedReply(
                        event.detail, claim.message_id, said
                    )
                # The view that goes with the last event must not say that Suro still writes.
                self.running.pop(task, None)
                # The last event comes after the save and the end of the step.
                for listener in running.listeners:
                    listener.put_nowait(event)
                    listener.put_nowait(None)

        self.failed.pop(claim.material_id, None)
        task = asyncio.create_task(reply())
        # From here, the task ends the step.
        claimed_step.set(None)
        self.running[task] = running
        task.add_done_callback(lambda ended: self.running.pop(ended, None))
        return events

    async def call(
        self,
        claim: Claim,
        conversation: TutorConversation,
        messages: list[dict[str, Any]],
        job: str,
        emit: Emit | None,
        *,
        concept_id: int | None,
        after_refusal: AfterRefusal,
    ) -> tuple[AiReply, tutor.TutorReply]:
        """One call of the conversation. It raises TurnFailed.

        The ledger gets the concept and what Suro does after a refusal. A refusal that makes the
        concept unavailable saves that mark before this raises.
        """
        if self.outside.clock.now() - claim.started_at > LAST_CALL_AFTER:
            log.warning("A tutor step on the material %d ran for too long.", claim.material_id)
            raise TurnFailed("broken")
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
            concept_id=concept_id,
            after_refusal=after_refusal,
        )
        # A pause of the advisor is not a finished reply either.
        fields = read(reply, job, tutor.TutorReply)
        if isinstance(fields, str):
            if fields == "broken":
                log.warning("A tutor reply on the material %d is not valid.", claim.material_id)
            if fields == "refused" and after_refusal == "concept_unavailable" and concept_id:
                await self._mark_unavailable(conversation.id, concept_id)
            raise TurnFailed(fields)
        # A reply for the learner with no words would leave the learner with nothing to read.
        if emit is not None and not fields.message.strip():
            raise TurnFailed("broken")
        return reply, fields

    async def _mark_unavailable(self, conversation_id: int, concept_id: int) -> None:
        """Saves the mark before the next call, so that no reply asks for the concept again."""

        async def write() -> None:
            async with self.database.transaction() as db:
                conversation = await db.get_one(
                    TutorConversation, conversation_id, with_for_update=True
                )
                await make_unavailable(db, concept_id, conversation)

        await save(
            write,
            log,
            retry="Suro could not mark a concept as unavailable. It tries again in %d s.",
            lost="Suro could not mark the concept %d as unavailable.",
            lost_args=(concept_id,),
        )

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

        The new first message after a pause is saved before them. The rules run in the same
        transaction.
        It tries again when the database fails, so that a paid reply that the learner has read
        stays. It raises TurnFailed.
        """
        start = history.position
        if history.opens:
            turns = [Turn(history.messages[0]), *turns]
        try:
            # The SDK sends a request as UTF-8, which cannot hold a lone surrogate.
            for turn in turns:
                json.dumps(turn.message["content"], ensure_ascii=False).encode()
        except UnicodeEncodeError:
            log.warning(
                "A tutor reply on the conversation %d has a lone surrogate.", conversation_id
            )
            raise TurnFailed("broken") from None
        contents = [json.dumps(turn.message["content"]) for turn in turns]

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
                            role=turn.message["role"],
                            content=content,
                            shown=turn.shown or None,
                            shown_as=turn.shown_as,
                            created_at=now,
                            message_id=claim.message_id if position == start else None,
                        )
                        for position, (turn, content) in enumerate(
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
