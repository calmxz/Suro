from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest

from suro import saving
from suro.database import Database
from suro.models import Base, Learner
from suro.outside import OutsideServices
from suro.outside.storage import LocalStorage
from tests.support import FixedClock, ScriptedAi, open_client, prepare_test_database

TEST_DATABASE = "suro_behavior_test"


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
