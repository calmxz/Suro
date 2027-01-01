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
from suro.models import Learner
from suro.outside import OutsideServices
from suro.outside.storage import LocalStorage
from tests.silent_connection_support import CLAIM, COMMIT, Proxy, Silence
from tests.support import FixedClock, ScriptedAi, open_client
from tests.teaching_support import events, rows
from tests.test_repeat_before_its_reply import ROUTES, Prepare, a_message

LIMIT = 1.0
# The limit, the 2 seconds in which the driver closes a connection, and the time of a slow computer.
IN_TIME = LIMIT + 2 + 3


@pytest.fixture
def short_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    # Before a Database is made, which reads it.
    limit = timedelta(seconds=LIMIT)
    monkeypatch.setattr(suro_database, "LONGEST_COMMAND", limit, raising=False)


@pytest.fixture
async def proxy(empty_database: Database) -> AsyncIterator[Proxy]:
    url = empty_database._engine.url.render_as_string(hide_password=False)
    proxy = Proxy(url)
    async with proxy.open():
        yield proxy


@pytest.fixture
async def proxied(short_limit: None, proxy: Proxy) -> AsyncIterator[Database]:
    database = Database(proxy.url)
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
    dialect = empty_database._engine.sync_engine.dialect
    real, failures = dialect.do_commit, [OSError("The answer to the commit got lost.")]

    def commit(connection: Any) -> None:
        real(connection)
        if failures:
            raise failures.pop()

    monkeypatch.setattr(dialect, "do_commit", commit)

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
        with pytest.raises(Exception):  # noqa: B017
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
    # The claim alone has more than ten commands, so it takes longer than the limit of each one.
    proxy.delay = LIMIT / 5

    reply = await through_proxy.post(path, json=body)

    assert events(reply)[-1]["type"] == "replied"


async def test_a_command_over_the_limit_fails_and_the_next_one_works(proxied: Database) -> None:
    async with asyncio.timeout(IN_TIME):
        with pytest.raises(Exception):  # noqa: B017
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

    await asyncio.gather(*(use() for _ in range(5)))
    proxy.freeze()

    async with asyncio.timeout(IN_TIME):
        assert await asyncio.gather(*(use() for _ in range(5))) == [1] * 5


@pytest.mark.parametrize("refused", ["_LIMIT_POSTGRES", "_END_STUCK"])
async def test_a_connection_works_when_postgres_refuses_a_limit(
    empty_database: Database,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    refused: str,
) -> None:
    monkeypatch.setattr(suro_database, refused, "SET ROLE nobody_with_this_name", raising=False)
    database = Database(empty_database._engine.url.render_as_string(hide_password=False))
    try:
        async with database.transaction() as db:
            assert await db.scalar(text("SELECT 1")) == 1
    finally:
        await database.close()

    assert "Postgres refused a limit of Suro" in caplog.text
