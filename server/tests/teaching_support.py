"""What the tests of the teaching share."""

import json
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Any

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from suro.database import Database
from suro.models import Base, TutorTurn
from suro.outside import AiRequest
from suro.tutor import tutor
from tests.support import (
    Scripted,
    ScriptedAi,
    ai_reply,
    checks_ended,
    concept,
    doubt_list,
    give_pdf,
    objective,
    split_json,
)

START = "/api/materials/{}/teaching/start"
MESSAGES = "/api/materials/{}/teaching/messages"
OFFER = "/api/materials/{}/teaching/offer"
TEACHING = "/api/materials/{}/teaching"

# The first objective teaches 4 concepts on pages 2 and 3, and builds on C5 of page 5. No
# concept of the first objective is on page 1 or 4.
SPLIT = split_json(
    [
        objective(
            "O1",
            [
                concept("C1", pages=[2]),
                concept("C2", pages=[3, 2]),
                concept("C3", pages=[3]),
                concept("C4", pages=[2]),
            ],
            builds_on=("C5",),
        ),
        objective("O2", [concept("C5", pages=[5]), concept("C6", pages=[4])]),
    ]
)


def tutor_json(
    message: str = "Cells make energy. What do cells make?",
    rating: str = "none",
    *,
    asks: bool = True,
    doubts: tuple[tuple[int, str], ...] = (),
    new_try: tuple[str, str, str] = ("", "", ""),
) -> str:
    """A tutor's reply. new_try: the question of a new try, its short answer, and criterion."""
    question, short_answer, criterion = new_try
    reply = {
        "message": message,
        "rating": rating,
        "asks_practice_question": asks,
        "doubted_statements": doubt_list(doubts),
        "new_try_question": question,
        "short_answer": short_answer,
        "mastery_criterion": criterion,
    }
    return json.dumps(reply)


def said(*args: Any, **kw: Any):
    return ai_reply(tutor_json(*args, **kw))


def rated(*ratings: tutor.Rating) -> list[Scripted]:
    """The replies of rating calls, in order: each one rates and writes nothing."""
    return [said("", rating, asks=False) for rating in ratings]


def events(response: httpx.Response) -> list[dict[str, Any]]:
    return [json.loads(line) for line in response.text.splitlines()]


async def ready_material(client: httpx.AsyncClient, ai: ScriptedAi) -> int:
    ai.replies = [ai_reply(SPLIT)]
    return await give_pdf(client, 5)


async def started(client: httpx.AsyncClient, ai: ScriptedAi) -> int:
    """Starts the first objective, and waits until its check for doubted statements ends."""
    material_id = await ready_material(client, ai)
    ai.scripts.setdefault("tutor", [said()])
    ai.scripts.setdefault("tutor_move", [said()])
    assert (await start_ended(client, material_id))[-1]["type"] == "replied"
    return material_id


async def start_ended(client: httpx.AsyncClient, material_id: int) -> list[dict[str, Any]]:
    """The events of a start, after its check for doubted statements ended."""
    shown = events(await client.post(START.format(material_id)))
    await checks_ended()
    return shown


async def send(client: httpx.AsyncClient, material_id: int, text: str) -> list[dict[str, Any]]:
    return events(await client.post(MESSAGES.format(material_id), json={"text": text}))


def tutor_requests(ai: ScriptedAi) -> list[AiRequest]:
    return [r for r in ai.requests if r.job.startswith("tutor")]


def learner_words(request: AiRequest) -> str:
    """The learner's message in the last user turn of a request that holds one."""
    for message in reversed(request.messages):
        first = message["content"][0]
        if message["role"] == "user" and first.get("text", "").startswith('{"learner_message"'):
            return json.loads(first["text"])["learner_message"]
    raise ValueError("No user turn of the request holds a learner's message.")


def note_of(request: AiRequest) -> str:
    """Code's note in the last user turn of a request."""
    return request.messages[-1]["content"][-1]["text"]


def sample(*messages: tuple[str, str]) -> str:
    """The end of a first message that quotes these messages: the kind of each one and its text."""
    lines = (json.dumps({kind: text}, ensure_ascii=False) for kind, text in messages)
    return tutor.WROTE_BEFORE.format(messages="\n".join(lines))


def handoff(request: AiRequest) -> str:
    """The last part of the first message: the instructions, their ending, and the quotes."""
    return request.messages[0]["content"][-1]["text"]


def handoff_messages(request: AiRequest) -> list[dict[str, str]]:
    """The last messages of the handoff, without the quotes for the learner's language after it."""
    record, found, _ = handoff(request).partition("\nGo on from there.")
    assert found
    return [json.loads(line) for line in record.splitlines() if line.startswith('{"')]


async def saved_turns(database: Database) -> list[TutorTurn]:
    async with database.transaction() as db:
        return list((await db.scalars(select(TutorTurn).order_by(TutorTurn.position))).all())


type Transaction = Callable[[], AbstractAsyncContextManager[AsyncSession]]


async def rows[Row: Base](database: Database, model: type[Row]) -> list[Row]:
    return await rows_in(database.transaction, model)


async def rows_in[Row: Base](transaction: Transaction, model: type[Row]) -> list[Row]:
    async with transaction() as db:
        return list((await db.scalars(select(model))).all())


def failing_after_commit(
    database: Database, saved: Callable[[Transaction], Awaitable[Any]]
) -> tuple[Transaction, list[bool]]:
    """A transaction that commits, and then reports a failure once, when `saved` is true.

    It also returns the list that holds True once the failure is reported.
    """
    real = database.transaction
    reported: list[bool] = []

    @asynccontextmanager
    async def transaction(*, snapshot: bool = False) -> AsyncGenerator[AsyncSession]:
        async with real(snapshot=snapshot) as db:
            yield db
        if not reported and await saved(real):
            reported.append(True)
            raise OSError("The connection dropped after the commit.")

    return transaction, reported


def lose_the_answer_to_the_next_commit(database: Database, monkeypatch: pytest.MonkeyPatch) -> None:
    """The next commit succeeds and reports an OSError, inside the transaction of Suro."""
    dialect = database._engine.sync_engine.dialect
    real, failures = dialect.do_commit, [OSError("The answer to the commit got lost.")]

    def commit(connection: Any) -> None:
        real(connection)
        if failures:
            raise failures.pop()

    monkeypatch.setattr(dialect, "do_commit", commit)
