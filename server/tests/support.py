import asyncio
import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

import httpx
from alembic import command
from alembic.config import Config
from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import create_async_engine

from suro.app import create_app
from suro.database import Database
from suro.outside import OutsideServices
from suro.settings import database_url

SERVER_FOLDER = Path(__file__).parent.parent

# No test makes a paid call, so no test gets a key.
for name in [name for name in os.environ if name.endswith("_API_KEY")]:
    del os.environ[name]


class FixedClock:
    def __init__(self) -> None:
        self.time = datetime(2026, 1, 1, tzinfo=UTC)

    def now(self) -> datetime:
        return self.time


@asynccontextmanager
async def open_client(
    database: Database, outside: OutsideServices
) -> AsyncGenerator[httpx.AsyncClient]:
    """Sends requests to Suro's API, with no server process and no network."""
    app = create_app(database, outside, web_origin="http://web.test")
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://suro.test") as client:
        yield client


def alembic_config(url: str) -> Config:
    config = Config(SERVER_FOLDER / "alembic.ini")
    config.attributes["database_url"] = url
    return config


async def prepare_test_database(name: str) -> str:
    """Makes an empty database, runs every migration on it, and returns its URL."""
    if not name.endswith("_test"):
        raise ValueError(f"{name} is deleted and made again, so its name must end with _test")
    main_url = make_url(database_url())
    engine = create_async_engine(main_url, isolation_level="AUTOCOMMIT")
    async with engine.connect() as connection:
        await connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        await connection.execute(text(f'CREATE DATABASE "{name}"'))
    await engine.dispose()

    url = main_url.set(database=name).render_as_string(hide_password=False)
    # Alembic starts its own event loop, so it needs its own thread.
    await asyncio.to_thread(command.upgrade, alembic_config(url), "head")
    return url
