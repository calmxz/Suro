from collections.abc import AsyncIterator

import httpx
import pytest

from suro.database import Database
from suro.models import Base
from suro.outside import OutsideServices, ScriptedAi
from tests.support import FixedClock, open_client, prepare_test_database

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
    return database


@pytest.fixture
def ai() -> ScriptedAi:
    return ScriptedAi()


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock()


@pytest.fixture
async def client(
    empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> AsyncIterator[httpx.AsyncClient]:
    async with open_client(empty_database, OutsideServices(ai=ai, clock=clock)) as client:
        yield client
