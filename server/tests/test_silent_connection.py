"""A database connection that goes silent: its request fails in time, and holds no step."""

import asyncio
import time
import uuid
from collections.abc import AsyncIterator
from datetime import timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import text, update

from suro import database as suro_database
from suro.database import Database
from suro.material.materials import lock_learner
from suro.models import Learner, Material
from suro.outside import AiRequest, OutsideServices
from suro.outside.storage import LocalStorage
from tests.silent_connection_support import CLAIM, COMMIT, Proxy, Silence
from tests.support import FixedClock, Scripted, ScriptedAi, open_client
from tests.teaching_support import events, lose_the_answer_to_the_next_commit, rated, rows
from tests.test_repeat_before_its_reply import ROUTES, Prepare, a_message

LIMIT = 1.0
# The limit, the 2 seconds in which SQLAlchemy closes a connection, and the time of a slow computer.
IN_TIME = LIMIT + 2 + 3


async def run_commands(database: Database, *commands: str) -> None:
    async with database.transaction() as db:
        for command in commands:
            await db.execute(text(command))


@pytest.fixture
def short_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    # Before a Database is made, which reads it.
    limit = timedelta(seconds=LIMIT)
    monkeypatch.setattr(suro_database, "LONGEST_COMMAND", limit)


@pytest.fixture
async def proxy(empty_database: Database) -> AsyncIterator[Proxy]:
    url = empty_database._engine.url.render_as_string(hide_password=False)
    proxy = Proxy(url)
    async with proxy.open():
        yield proxy


@pytest.fixture
async def proxied(short_limit: None, proxy: Proxy) -> AsyncIterator[Database]:
    # The fixture `database` has a pool too, and Postgres allows 100 connections: see ADR 0018.
    database = Database(proxy.url, max_connections=3)
    yield database
    await database.close()


@pytest.fixture
async def through_proxy(
    proxied: Database, ai: ScriptedAi, clock: FixedClock, storage: LocalStorage
) -> AsyncIterator[httpx.AsyncClient]:
    """A server of Suro that reaches the same database through the proxy."""
    outside = OutsideServices(ai=ai, clock=clock, storage=storage)
    async with open_client(proxied, outside) as client:
        yield client


@pytest.mark.parametrize("hides_close", [False, True], ids=["closed", "close hidden"])
@pytest.mark.parametrize(
    ("at", "arrives"),
    [(CLAIM, True), (CLAIM, False), (COMMIT, False), (COMMIT, True)],
    ids=["claim unanswered", "claim lost", "commit lost", "commit unanswered"],
)
async def test_the_next_request_gets_its_reply_when_a_claim_goes_silent(
    client: httpx.AsyncClient,
    through_proxy: httpx.AsyncClient,
    proxy: Proxy,
    ai: ScriptedAi,
    clock: FixedClock,
    at: bytes,
    arrives: bool,
    hides_close: bool,
) -> None:
    path, body = await a_message(client, ai, clock)
    headers = {"Message-Id": str(uuid.uuid4())}
    asked = len(ai.requests)
    proxy.silence = Silence(at, arrives, hides_close)

    async def post() -> httpx.Response:
        return await through_proxy.post(path, json=body, headers=headers)

    began = time.monotonic()
    hangs = asyncio.ensure_future(post())
    try:
        async with asyncio.timeout(IN_TIME):
            await proxy.silence.began.wait()
            # The same request again, as after a lost answer.
            repeat = await post()
            await asyncio.wait([hangs])
    finally:
        hangs.cancel()
        await asyncio.wait([hangs])

    assert time.monotonic() - began >= LIMIT
    assert isinstance(hangs.exception(), Exception)
    assert repeat.status_code == 200, repeat.text
    assert events(repeat)[-1]["type"] == "replied"
    # One reply is paid, and not two.
    assert ai.jobs()[asked:] == ["tutor_rating", "tutor_move"]


@pytest.mark.parametrize(("prepare", "calls"), ROUTES.values(), ids=ROUTES.keys())
async def test_the_next_request_can_claim_when_a_saved_claim_reports_a_failure(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    clock: FixedClock,
    monkeypatch: pytest.MonkeyPatch,
    prepare: Prepare,
    calls: list[str],
) -> None:
    path, body = await prepare(client, ai, clock)
    headers = {"Message-Id": str(uuid.uuid4())}
    asked = len(ai.requests)
    lose_the_answer_to_the_next_commit(empty_database, monkeypatch)

    with pytest.raises(OSError, match="got lost"):
        await client.post(path, json=body, headers=headers)
    again = await client.post(path, json=body, headers=headers)

    assert again.status_code == 200, again.text
    assert events(again)[-1]["type"] == "replied"
    assert [job for job in ai.jobs()[asked:] if job != "doubt_check"] == calls


async def test_the_cleanup_of_a_failed_claim_leaves_a_later_step(
    client: httpx.AsyncClient,
    through_proxy: httpx.AsyncClient,
    proxy: Proxy,
    empty_database: Database,
    ai: ScriptedAi,
    clock: FixedClock,
) -> None:
    path, body = await a_message(client, ai, clock)
    later = clock.now() + timedelta(minutes=1)

    async def another_claims() -> None:
        async with empty_database.transaction() as db:
            await db.execute(update(Learner).values(step_started_at=later))

    proxy.silence = Silence(COMMIT, arrives=True, hides_close=False, then=another_claims)

    async with asyncio.timeout(IN_TIME):
        with pytest.raises(TimeoutError):
            await through_proxy.post(path, json=body)

    [learner] = await rows(empty_database, Learner)
    assert learner.step_started_at == later


async def test_a_slow_claim_inside_the_limit_gets_its_reply(
    client: httpx.AsyncClient,
    through_proxy: httpx.AsyncClient,
    proxy: Proxy,
    ai: ScriptedAi,
    clock: FixedClock,
) -> None:
    path, body = await a_message(client, ai, clock)
    [rating] = rated("weak")
    claimed: list[float] = []

    def rate(_: AiRequest) -> Scripted:
        claimed.append(time.monotonic() - began)
        # Only the claim is slow, so that the test is not.
        proxy.delay = 0
        return rating

    ai.scripts["tutor_rating"] = [rate]
    proxy.delay = LIMIT / 5

    began = time.monotonic()
    reply = await through_proxy.post(path, json=body)

    # Each command stays inside the limit, and the claim as a whole does not.
    assert claimed[0] > LIMIT
    assert events(reply)[-1]["type"] == "replied"


async def test_a_command_over_the_limit_fails_and_the_next_one_works(proxied: Database) -> None:
    async with asyncio.timeout(IN_TIME):
        with pytest.raises(TimeoutError):
            async with proxied.transaction() as db:
                await db.execute(text("SELECT pg_sleep(30)"))
        async with proxied.transaction() as db:
            assert await db.scalar(text("SELECT 1")) == 1


async def test_requests_after_every_idle_connection_went_silent_all_work(
    proxied: Database, proxy: Proxy
) -> None:
    async def use() -> Any:
        async with proxied.transaction() as db:
            return await db.scalar(text("SELECT 1 FROM pg_sleep(0.2)"))

    await asyncio.gather(*(use() for _ in range(3)))
    proxy.freeze()

    async with asyncio.timeout(IN_TIME):
        assert await asyncio.gather(*(use() for _ in range(3))) == [1] * 3


@pytest.mark.parametrize("refused", ["_LIMIT_POSTGRES", "_END_STUCK"])
async def test_a_connection_works_when_postgres_refuses_a_limit(
    empty_database: Database,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    refused: str,
) -> None:
    monkeypatch.setattr(suro_database, refused, "SET ROLE nobody_with_this_name")
    database = Database(empty_database._engine.url.render_as_string(hide_password=False))
    try:
        async with database.transaction() as db:
            assert await db.scalar(text("SELECT 1")) == 1
    finally:
        await database.close()

    assert "Postgres refused a part of the setup" in caplog.text


async def test_the_lock_of_a_silent_connection_ends_while_another_connection_works(
    proxied: Database, proxy: Proxy
) -> None:
    started, over = asyncio.Event(), asyncio.Event()

    async def work() -> None:
        async with proxied.transaction() as db:
            while not over.is_set():
                await db.execute(text("SELECT pg_sleep(0.1)"))
                started.set()

    working = asyncio.create_task(work())
    await started.wait()
    # Postgres gets only the first part of the command, and waits for the rest.
    proxy.silence = Silence(CLAIM, arrives=True, hides_close=True)
    with pytest.raises(TimeoutError):
        async with proxied.transaction() as db:
            await lock_learner(db)
            await db.execute(update(Learner).values(step_started_at=None))
    over.set()
    # Its connection works, and it is the next one that the pool gives out.
    await working

    async with proxied.transaction() as db:
        await lock_learner(db)


async def test_a_claim_whose_commit_ends_after_the_limit_holds_no_step(
    through_proxy: httpx.AsyncClient, proxy: Proxy, empty_database: Database
) -> None:
    # Postgres works on the commit of the claim for longer than the request waits for it.
    await run_commands(
        empty_database,
        "CREATE FUNCTION slow_commit() RETURNS trigger LANGUAGE plpgsql"
        " AS $$ BEGIN PERFORM pg_sleep(4); RETURN NULL; END $$",
        "CREATE CONSTRAINT TRIGGER slow_commit AFTER UPDATE ON learners"
        " DEFERRABLE INITIALLY DEFERRED FOR EACH ROW"
        " WHEN (NEW.step_started_at IS NOT NULL) EXECUTE FUNCTION slow_commit()",
    )
    try:
        proxy.silence = Silence(COMMIT, arrives=True, hides_close=True)
        with pytest.raises(TimeoutError):
            await through_proxy.post("/api/materials/text", json={"text": "Cells."})

        # It waits for the lock until the commit ends.
        async with empty_database.transaction() as db:
            learner = await lock_learner(db)
    finally:
        await run_commands(empty_database, "DROP FUNCTION slow_commit CASCADE")

    assert len(await rows(empty_database, Material)) == 1
    assert learner.step_started_at is None
