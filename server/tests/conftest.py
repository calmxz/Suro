import asyncio
import os
from collections.abc import AsyncIterator, Generator
from functools import cache
from pathlib import Path

import httpx
import pytest
from sqlalchemy import NullPool, text
from sqlalchemy.ext.asyncio import create_async_engine

from suro import saving
from suro.database import Database
from suro.models import Base, Learner
from suro.outside import OutsideServices
from suro.outside.storage import LocalStorage
from suro.settings import database_url
from tests.claude_log_support import Computer
from tests.support import FixedClock, ScriptedAi, open_client, prepare_test_database, slot_suffix

TEST_DATABASE = "suro_behavior_test"

# Two runs with a slot work side by side, and Postgres allows 100 connections: see ADR 0018.
MOST_WORKERS_WITH_A_SLOT = 6


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--shard", help="Run one part of the tests, such as 2/8. CI runs all parts.")


@cache
def files_of_shard(shard: str) -> set[Path]:
    """The test files of one part. Each file goes to the part with the least code so far.

    A part has whole files, so that it does not load the others: that takes longer than most files.
    """
    number, count = map(int, shard.split("/"))
    files = sorted(Path(__file__).parent.rglob("test_*.py"))
    parts: list[tuple[int, int, list[Path]]] = [(0, n, []) for n in range(count)]
    for file in sorted(files, key=lambda f: f.stat().st_size, reverse=True):
        size, n, chosen = min(parts)
        parts[n] = (size + file.stat().st_size, n, [*chosen, file])
        parts.sort(key=lambda part: part[1])
    return set(parts[number - 1][2])


def pytest_ignore_collect(collection_path: Path, config: pytest.Config) -> bool | None:
    shard = config.option.shard
    if shard and collection_path.name.startswith("test_") and collection_path.suffix == ".py":
        return collection_path not in files_of_shard(shard) or None
    return None


@pytest.hookimpl(wrapper=True)
def pytest_cmdline_main(config: pytest.Config) -> Generator[None, object, object]:
    """Limits the workers of a run with a slot, before xdist reads the limit."""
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
    async with database.transaction() as db:
        # One statement, because each one waits for the database, and each test runs this.
        deletes = "; ".join(f"DELETE FROM {t.name}" for t in reversed(Base.metadata.sorted_tables))
        await db.execute(text(f"DO $$ BEGIN {deletes}; END $$"))
        # The migration adds the owner's learner, so each test starts with it too.
        db.add(Learner(spends_owner_budget=True))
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
async def client(
    empty_database: Database, ai: ScriptedAi, clock: FixedClock, storage: LocalStorage
) -> AsyncIterator[httpx.AsyncClient]:
    outside = OutsideServices(ai=ai, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        yield client
