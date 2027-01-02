import asyncio

from alembic import context
from sqlalchemy import Connection, make_url, pool
from sqlalchemy.ext.asyncio import create_async_engine

# With the tables of suro.models, which it imports.
from suro.assessment.assessment_models import Base
from suro.gap import gap_models  # noqa: F401
from suro.material import ocr_models, reading_questions  # noqa: F401
from suro.settings import COPY_DATABASE, LOCAL_DATABASE_URL


def run(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def connect_and_run() -> None:
    # Only code names another database, such as migrate.py and the tests. The command line reaches
    # the copy, so a slip cannot change the main database: see ADR 0023.
    copy = make_url(LOCAL_DATABASE_URL).set(database=COPY_DATABASE)
    url = context.config.attributes.get("database_url", copy)
    engine = create_async_engine(url, poolclass=pool.NullPool)
    async with engine.connect() as connection:
        await connection.run_sync(run)
    await engine.dispose()


asyncio.run(connect_and_run())
