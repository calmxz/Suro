"""One order of requests of a learner, some of them at the same moment: see teaching/random_orders.

The order decides when each request arrives and how each AI call ends. These must hold after it:

1. Suro makes at most one paid call of each kind for a message ID that it saved, and none once it
   confirmed the message. The calls of an earlier try whose reply failed do not count, because the
   same message then runs again: see ADR 0025. An objective gets one check for doubted statements.
2. No work is lost that Suro confirmed as saved, unless the learner deleted it. The teaching also
   never goes back to an earlier concept or state.
3. No step of the learner is held when no request and no background work runs, and each of those ends.
4. No request ends with a server error, or with an answer that nobody can read. Only the stream of
   a reply can break off, when the learner deleted the session before its view.
5. No reply is lost that Suro paid for, and that arrived whole.
6. Suro never says "still working" to a request whose own reply it prepares or writes: a repeat gets
   that reply. When another message has the step of the learner, the refusal is right.
"""

import asyncio
import itertools
import uuid
from collections import Counter
from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Literal

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from suro.database import Database
from suro.models import Learner
from suro.outside import BROKEN_OFF, AiReply, AiRequest
from suro.teaching.teaching import BUSY
from suro.tutor.tutor_queries import conversation_of
from tests.gap_support import ASK, tried
from tests.quiz_support import QUIZ_START, judged
from tests.support import (
    FixedClock,
    Scripted,
    ScriptedAi,
    ai_reply,
    app_tasks,
    check_reply,
    check_tasks,
    concept,
    objective,
    split_json,
)
from tests.teaching_support import MESSAGES, OFFER, START, TEACHING, events, said

# Two strong answers bring the offer of the quiz, and a third one ends the teaching.
SPLIT = split_json([objective("O1", [concept("C1"), concept("C2"), concept("C3")])])

# "repeat" sends the newest start or message again, with its ID, and "repeat older" the one before.
Ask = Literal[
    "message",
    "side question",
    "repeat",
    "repeat older",
    "start",
    "take the quiz",
    "go on learning",
    "start the quiz",
    "delete",
]
# Where the session is before the first move.
# "try": the question of a new try is open, so the learner can send a side question, and no message.
At = Literal["new", "teaching", "offer", "ended", "try"]
# How a call of the tutor ends. A call that rates no answer takes "weak" as "strong".
End = Literal["strong", "weak", "refused", "broken off", "no connection"]
# "after": no reply runs any more. "during": Suro waits for the AI. A number: the AI answers the
# call that waits, and Suro then ends this many transactions, or waits for its next call.
When = Literal["after", "during"] | int

# The states of the teaching in the order in which the learner reaches them.
PLACES = {"teaching": 1, "offer_open": 1, "ended": 2, "quiz": 3, "gap_question": 4}
GOOD_ENDS = ("strong", "weak")
# Seconds. A move that waits longer waits forever.
LONGEST_WAIT = 10
# Seconds. Longer than another request needs to be refused.
SLOW_CLAIM = 0.03


@dataclass(frozen=True)
class Move:
    when: When
    # They are sent at the same moment.
    asks: tuple[Ask, ...]


@dataclass(frozen=True)
class Order:
    at: At
    moves: tuple[Move, ...]
    # Of each call of the tutor, in order. Each later one ends with "strong".
    ends: tuple[End, ...] = ()
    # The check for doubted statements ends only after the last move.
    slow_check: bool = False
    # Each request waits after its first transaction, which claims the step for its reply. Without
    # this, a repeat hardly ever arrives between the claim and the start of the reply.
    slow_claim: bool = False


class RuleBroken(AssertionError):
    pass


class CountingDatabase(Database):
    """Counts the transactions that ended. An order has no other clock that is the same each time."""

    ended = 0
    # See Order.
    slow_claim = False

    @asynccontextmanager
    async def transaction(self, *, snapshot: bool = False) -> AsyncGenerator[AsyncSession]:
        try:
            async with super().transaction(snapshot=snapshot) as db:
                yield db
        finally:
            self.ended += 1
        current = _current.get()
        if self.slow_claim and current is not None and not current.has_claimed:
            current.has_claimed = True
            await asyncio.sleep(SLOW_CLAIM)


class TickingClock(FixedClock):
    """No two steps of the learner start at the same time, because a step ends only the one that has its time."""

    def now(self) -> datetime:
        self.time += timedelta(milliseconds=1)
        return self.time


@dataclass
class Try:
    """One request to Suro, with the calls of the tutor that it caused: the job and the end."""

    ask: str
    message_id: str | None = None
    text: str | None = None
    # The open question of a new try, for a side question.
    question_id: int | None = None
    # Suro had confirmed the message before this request.
    was_confirmed: bool = False
    calls: list[tuple[str, End]] = field(default_factory=list)
    # Suro said that it is still working. Without it, the request had the step, or can have had it.
    is_busy: bool = False
    # Its first transaction has ended.
    has_claimed: bool = False
    # The places of its start and its end in the order of these moments of all requests.
    sent: int = 0
    answered: int = 0

    @property
    def paid(self) -> list[str]:
        """The jobs that gave a usable reply, unless the whole try failed: see rule 1."""
        if not self.calls or self.calls[-1][1] not in GOOD_ENDS:
            return []
        return [job for job, end in self.calls if end in GOOD_ENDS]


# The request that runs. A task copies it, so a reply in the background keeps the one it belongs to.
_current: ContextVar[Try | None] = ContextVar("current", default=None)


class OrderedAi(ScriptedAi):
    """Holds each call of the tutor until the order ends it."""

    def __init__(self, order: Order) -> None:
        super().__init__(ai_reply(SPLIT))
        # The first answer of the quiz leaves the first concept open for a new try.
        self.scripts["judge"] = [judged("probe", "It left out the food."), judged()]
        self.ends: list[End] = list(order.ends)
        self.slow_check = order.slow_check
        # False until the session is where the order starts.
        self.holds = False
        # The tutor writes the question of a new try, on the way to the start "try".
        self.asks_try = False
        self.held: list[asyncio.Event] = []
        self.check_ends = asyncio.Event()

    async def next_reply(self, request: AiRequest) -> Scripted:
        if request.job == "doubt_check":
            await super().next_reply(request)
            if self.slow_check:
                await self.check_ends.wait()
            return check_reply((1, "Cells."))
        if not request.job.startswith("tutor"):
            return await super().next_reply(request)
        self.scripts[request.job] = [said()]
        await super().next_reply(request)
        end: End = "strong"
        if self.holds:
            end = self.ends.pop(0) if self.ends else "strong"
            held = asyncio.Event()
            self.held.append(held)
            await held.wait()
        if (current := _current.get()) is not None:
            current.calls.append((request.job, end))
        return self.reply(request.job, end)

    def reply(self, job: str, end: End) -> AiReply | BaseException:
        if end == "refused":
            return ai_reply("", stop_reason="refusal")
        if end == "broken off":
            return ai_reply("", stop_reason=BROKEN_OFF)
        if end == "no connection":
            return ConnectionError("The network is down.")
        if self.asks_try:
            return tried()
        return said("", end, asks=False) if job == "tutor_rating" else said()

    def end_first(self) -> None:
        if self.held:
            self.held.pop(0).set()


class Run:
    def __init__(self, order: Order, database: CountingDatabase, ai: OrderedAi) -> None:
        self.order = order
        self.database = database
        self.ai = ai
        self.clock = TickingClock()
        self.client: httpx.AsyncClient
        self.material_id = 0
        # The open question at the start "try".
        self.question_id = 0
        self.moments = itertools.count()
        self.tries: list[Try] = []
        self.requests: list[asyncio.Task[None]] = []
        # What Suro confirmed: the turns of each view, the messages, and the choices.
        self.views: list[list[dict[str, str]]] = []
        self.confirmed: dict[str, str | None] = {}
        # The checks for doubted statements that Suro paid for before the order.
        self.earlier_checks = 0
        self.quiz_started = False
        self.went_on = False
        self.deleted = False
        # The requests whose reply arrived whole, and failed.
        self.lost: list[Try] = []
        # The place of the state, and the position of the concept, when nothing ran the last time.
        self.progress = (0, 0)
        self.errors: list[tuple[str, str, BaseException | None]] = []

    def broken(self, rule: int, problem: str, cause: BaseException | None = None) -> RuleBroken:
        log = "\n".join(f"  {t.ask} {t.message_id or ''} {t.calls}" for t in self.tries)
        error = RuleBroken(f"Rule {rule}: {problem}\nThe requests and their AI calls:\n{log}")
        error.__cause__ = cause
        return error

    def ask(self, ask: Ask) -> None:
        """Sends the request, and does not wait for its answer."""
        new = Try(ask)
        if ask in ("repeat", "repeat older"):
            sent = list({t.message_id: t for t in self.tries if t.message_id}.values())
            place = 1 if ask == "repeat" else 2
            if len(sent) < place:
                return
            earlier = sent[-place]
            is_confirmed = earlier.message_id in self.confirmed
            new = Try(ask, earlier.message_id, earlier.text, earlier.question_id, is_confirmed)
        elif ask in ("start", "message", "side question"):
            new.message_id = str(uuid.uuid4())
            new.text = None if ask == "start" else f"Message {len(self.tries)}."
            new.question_id = self.question_id if ask == "side question" else None
        new.sent = next(self.moments)
        self.tries.append(new)
        self.requests.append(asyncio.create_task(self._send(new), name=ask))

    async def _send(self, new: Try) -> None:
        _current.set(new)
        session = f"/api/materials/{self.material_id}"
        method, path, body = "POST", QUIZ_START.format(self.material_id), None
        if new.message_id is not None:
            path = (START if new.text is None else MESSAGES).format(self.material_id)
            body = None if new.text is None else {"text": new.text}
            if new.question_id is not None:
                path = ASK.format(self.material_id)
                body = {"question_id": new.question_id, "text": new.text}
        elif new.ask in ("take the quiz", "go on learning"):
            path = OFFER.format(self.material_id)
            body = {"accept": new.ask == "take the quiz"}
        elif new.ask == "delete":
            method, path = "DELETE", session
        headers = {} if new.message_id is None else {"Message-Id": new.message_id}
        try:
            response = await self.client.request(method, path, json=body, headers=headers)
            if response.status_code == 200:
                self._note_answer(new, response)
        except Exception as error:  # noqa: BLE001 -- A server error, or an answer that nobody can read.
            self.errors.append((new.ask, repr(error), error))
            return
        finally:
            new.answered = next(self.moments)
        new.is_busy = response.status_code == 409 and response.json()["detail"] == BUSY
        if response.status_code >= 500:
            self.errors.append((new.ask, f"{response.status_code} {response.text}", None))

    def _note_answer(self, new: Try, response: httpx.Response) -> None:
        if new.ask == "delete":
            self.deleted = True
            return
        view = response.json() if new.message_id is None else events(response)[-1].get("teaching")
        if view is None:
            # The reply failed, so Suro confirmed nothing.
            if new.paid:
                self.lost.append(new)
            return
        self.views.append(view["turns"])
        if new.message_id is not None:
            self.confirmed[new.message_id] = new.text
        elif new.ask == "go on learning":
            self.went_on = True
        else:
            self.quiz_started = True

    def is_idle(self) -> bool:
        if not all(request.done() for request in self.requests):
            return False
        is_check_held = self.ai.slow_check and not self.ai.check_ends.is_set()
        return set(app_tasks()) <= set(check_tasks() if is_check_held else [])

    async def until(self, condition: Callable[[], bool]) -> None:
        """Waits until the condition holds, or until nothing runs."""
        try:
            async with asyncio.timeout(LONGEST_WAIT):
                # Not a time: on Windows, the shortest sleep is longer than a transaction.
                while not condition() and not self.is_idle():  # noqa: ASYNC110
                    await asyncio.sleep(0)
        except TimeoutError:
            running = [task.get_name() for task in self.requests if not task.done()]
            running += [getattr(task.get_coro(), "__qualname__", "") for task in app_tasks()]
            raise self.broken(3, f"After {LONGEST_WAIT} s, this still runs: {running}") from None

    async def end_replies(self) -> None:
        while not self.is_idle():
            await self.until(lambda: bool(self.ai.held))
            self.ai.end_first()
        async with self.database.transaction() as db:
            if await db.scalar(select(Learner.step_started_at)) is not None:
                raise self.broken(3, "A step of the learner is held, and nothing runs.")
            conversation = await conversation_of(db, self.material_id)
        if conversation is not None:
            place = PLACES[conversation.state]
            progress = (place, conversation.concept_position)
            if min(progress[0] - self.progress[0], progress[1] - self.progress[1]) < 0:
                raise self.broken(2, f"The teaching went back from {self.progress} to {progress}.")
            self.progress = progress

    async def take(self, move: Move) -> None:
        if move.when == "after":
            await self.end_replies()
        else:
            await self.until(lambda: bool(self.ai.held))
            if move.when != "during":
                goal = self.database.ended + move.when
                self.ai.end_first()
                await self.until(lambda: bool(self.ai.held) or self.database.ended >= goal)
        for ask in move.asks:
            self.ask(ask)

    async def run(self) -> None:
        await self.end_replies()
        self.ai.holds = True
        for move in self.order.moves:
            await self.take(move)
        await self.end_replies()
        self.ai.check_ends.set()
        await self.end_replies()
        await self.check()

    async def check(self) -> None:
        for ask, problem, error in self.errors:
            if not (error is not None and self.deleted and _is_gone(error)):
                raise self.broken(4, f"The request {ask!r} ended with {problem}", error)
        if self.lost:
            raise self.broken(5, f"Suro lost the paid reply to {self.lost[0].message_id}.")
        self.check_busy()
        saved = set(self.confirmed)
        if not self.deleted:
            try:
                response = await self.client.get(TEACHING.format(self.material_id))
            except Exception as error:
                raise self.broken(4, f"The view ended with {error!r}", error) from error
            if response.status_code != 200:
                raise self.broken(2, f"The session is gone: {response.text}")
            view = response.json()
            saved |= set(view["message_ids"])
            self.check_saved(view)
        for message_id in saved:
            tries = [t for t in self.tries if t.message_id == message_id]
            paid = Counter(job for t in tries for job in t.paid)
            if any(count > 1 for count in paid.values()) or any(
                t.calls for t in tries if t.was_confirmed
            ):
                raise self.broken(1, f"Suro paid again for {message_id}.")
            # Each saved message has a call. Without a count, rule 1 could not fail.
            if not any(t.calls for t in tries):
                raise RuntimeError(f"The order counted no call for {message_id}.")
        if self.earlier_checks + self.ai.jobs().count("doubt_check") > 1:
            raise self.broken(1, "Suro checked the same objective twice.")

    def check_busy(self) -> None:
        with_reply = [t for t in self.tries if t.message_id is not None]
        for refused in (t for t in with_reply if t.is_busy):
            if not any(
                other.message_id != refused.message_id
                and not other.is_busy
                and other.sent < refused.answered
                and refused.sent < other.answered
                for other in with_reply
            ):
                raise self.broken(
                    6, f"Suro was busy for {refused.message_id}, and no other message had the step."
                )

    def check_saved(self, view: dict[str, Any]) -> None:
        turns = view["turns"]
        for shown in self.views:
            if turns[: len(shown)] != shown:
                raise self.broken(2, f"Suro showed these turns: {shown}\nNow it has: {turns}")
        texts = Counter(turn["text"] for turn in turns if turn["role"] == "learner")
        for message_id, text in self.confirmed.items():
            if message_id not in view["message_ids"] or (text is not None and texts[text] != 1):
                raise self.broken(2, f"Suro confirmed {message_id} ({text}). It has: {turns}")
        if self.quiz_started and view["state"] != "quiz":
            raise self.broken(2, f"The quiz started, and the state is {view['state']}.")
        if self.went_on and view["state"] == "offer_open":
            raise self.broken(2, "The learner went on learning, and the offer is open again.")


def _is_gone(error: BaseException) -> bool:
    """The learner deleted the session between the end of a reply and its view: see streamed."""
    if isinstance(error, BaseExceptionGroup):
        return all(_is_gone(inner) for inner in error.exceptions)
    if getattr(error, "status_code", None) == 404:
        return True
    return error.__cause__ is not None and _is_gone(error.__cause__)
