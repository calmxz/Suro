import asyncio
import os
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine

from suro import saving
from suro.database import Database
from suro.models import Base, Learner
from suro.outside import OutsideServices
from suro.outside.storage import LocalStorage
from suro.settings import database_url
from tests.support import FixedClock, ScriptedAi, open_client, prepare_test_database

TEST_DATABASE = "suro_behavior_test"


def pytest_sessionstart(session: pytest.Session) -> None:
    """Takes the lock of the run, before any test deletes a database.

    A run on workers and a run in one process use other databases, so each kind has its own
    lock. Postgres frees the lock when the connection ends, also when the run is killed.
    """
    config = session.config
    # The run that started this worker holds the lock.
    if "PYTEST_XDIST_WORKER" in os.environ or config.option.collectonly:
        return
    kind = "one process" if config.getoption("dist", "no") == "no" else "workers"
    # The connection stays open between two calls of this runner, until the end of the run.
    runner = asyncio.Runner()
    config.add_cleanup(runner.close)
    engine = create_async_engine(database_url(), isolation_level="AUTOCOMMIT")
    config.add_cleanup(lambda: runner.run(engine.dispose()))
    connection = runner.run(_connect(engine.connect()))
    config.add_cleanup(lambda: runner.run(connection.close()))
    lock = text("SELECT pg_try_advisory_lock(hashtext(:name))")
    if not runner.run(connection.scalar(lock, {"name": f"suro tests, {kind}"})):
        pytest.exit(
            "Another run of pytest uses the same test databases. "
            "Wait until it ends, and then start this run again.",
            returncode=1,
        )


async def _connect(connection: AsyncConnection) -> AsyncConnection:
    return await connection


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
        for table in reversed(Base.metadata.sorted_tables):
            await db.execute(table.delete())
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
def fast_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(saving, "RETRY_WAITS", (0, 0, 0))


@pytest.fixture
async def client(
    empty_database: Database, ai: ScriptedAi, clock: FixedClock, storage: LocalStorage
) -> AsyncIterator[httpx.AsyncClient]:
    outside = OutsideServices(ai=ai, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        yield client
