import asyncio
import os
from collections.abc import AsyncIterator, Generator
from pathlib import Path

import httpx
import pytest
from sqlalchemy import NullPool, text
from sqlalchemy.ext.asyncio import create_async_engine

from suro import saving
from suro.database import Database
from suro.outside import Ocr, OutsideServices
from suro.outside.storage import LocalStorage
from suro.settings import database_url
from tests.claude_log_support import Computer
from tests.support import (
    FixedClock,
    ScriptedAi,
    empty,
    open_client,
    prepare_test_database,
    slot_suffix,
)

TEST_DATABASE = "suro_behavior_test"

# Two runs with a slot work side by side, and Postgres allows 100 connections: see ADR 0018.
MOST_WORKERS_WITH_A_SLOT = 6

# Nothing answers here, so a test that needs the database fails and touches nobody's data.
NO_DATABASE_URL = "postgresql+asyncpg://nobody@127.0.0.1:1/none"


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--shard", help="Run one part of the tests, such as 1/2. CI runs all parts.")
    parser.addoption(
        "--fast",
        action="store_true",
        help="Run only the fast tests. They need no database, so Docker can be off.",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Keeps the tests of --fast, or the ones of a shard.

    A shard of 2 gets every second test, so that a slow file spreads over the shards.
    """
    if config.option.fast:
        items[:] = [item for item in items if is_fast(item)]
    if shard := config.option.shard:
        number, count = map(int, shard.split("/"))
        items[:] = items[number - 1 :: count]


def is_fast(item: pytest.Item) -> bool:
    fixtures = item.fixturenames if isinstance(item, pytest.Function) else []
    marks = {mark.name for mark in item.iter_markers()}
    return "database" not in fixtures and not marks & {"database", "slow"}


@pytest.hookimpl(wrapper=True)
def pytest_cmdline_main(config: pytest.Config) -> Generator[None, object, object]:
    """Takes the database away from a fast run, and limits the workers of a run with a slot.

    It does so before xdist reads the limit and starts the workers.
    """
    if config.option.fast:
        # The workers get the environment of this process.
        os.environ["SURO_DATABASE_URL"] = NO_DATABASE_URL
    if os.environ.get("SURO_TEST_SLOT"):
        limit = config.option.maxprocesses or MOST_WORKERS_WITH_A_SLOT
        config.option.maxprocesses = min(limit, MOST_WORKERS_WITH_A_SLOT)
    return (yield)


def pytest_sessionstart(session: pytest.Session) -> None:
    """Takes the lock of the run, before any test deletes a database.

    Postgres frees the lock when the connection ends, also when the process of the run is killed.
    """
    config = session.config
    # The run that started a worker holds the lock. A list of the tests deletes no database.
    if "PYTEST_XDIST_WORKER" in os.environ or config.option.collectonly:
        return
    if config.option.fast:  # Such a run reaches no database, so it has nothing to lock.
        return
    try:
        lock_name = f"suro tests{slot_suffix()}"
    except ValueError as error:
        pytest.exit(str(error), returncode=1)
    # The connection stays open between two calls of this runner, until the end of the run.
    runner = asyncio.Runner()
    config.add_cleanup(runner.close)
    engine = create_async_engine(database_url(), isolation_level="AUTOCOMMIT", poolclass=NullPool)
    try:
        connection = runner.run(engine.connect().start())
    except OSError as error:
        pytest.exit(f"The test database does not answer. Is Docker running? {error}", returncode=1)
    config.add_cleanup(lambda: runner.run(connection.close()))
    lock = text(f"SELECT pg_try_advisory_lock(hashtext('{lock_name}'))")
    if not runner.run(connection.scalar(lock)):
        message = (
            "Another run of pytest uses the test databases. "
            "Wait until it ends, and then start this run again."
        )
        if slot := os.environ.get("SURO_TEST_SLOT"):
            message = (
                f"Another run of pytest in slot {slot} uses the test databases. "
                "Wait until it ends, or start this run again in another slot."
            )
        pytest.exit(message, returncode=1)


@pytest.fixture(scope="session")
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(scope="session")
async def database(anyio_backend: str) -> AsyncIterator[Database]:
    database = Database(await prepare_test_database(TEST_DATABASE))
    yield database
    await database.close()


@pytest.fixture
async def empty_database(database: Database) -> Database:
    await empty(database)
    return database


@pytest.fixture
def ai() -> ScriptedAi:
    return ScriptedAi()


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock()


@pytest.fixture
def storage(tmp_path: Path) -> LocalStorage:
    return LocalStorage(tmp_path / "materials")


@pytest.fixture
def computer(tmp_path: Path) -> Computer:
    return Computer(tmp_path)


@pytest.fixture
def fast_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(saving, "RETRY_WAITS", (0, 0, 0))


@pytest.fixture
def ocr() -> Ocr | None:
    """No OCR. A test file on scans gives a ScriptedOcr in its place."""
    return None


@pytest.fixture
async def client(
    empty_database: Database,
    ai: ScriptedAi,
    clock: FixedClock,
    storage: LocalStorage,
    ocr: Ocr | None,
) -> AsyncIterator[httpx.AsyncClient]:
    outside = OutsideServices(ai=ai, clock=clock, storage=storage, ocr=ocr)
    async with open_client(empty_database, outside) as client:
        yield client
