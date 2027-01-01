import logging
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager
from contextvars import ContextVar
from datetime import timedelta
from typing import Any

import asyncpg
from sqlalchemy import event
from sqlalchemy.engine import ExceptionContext
from sqlalchemy.exc import InvalidatePoolError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from suro.saving import save

log = logging.getLogger(__name__)

_transaction_is_open: ContextVar[bool] = ContextVar("transaction_is_open", default=False)

# A command that gets no answer for this long fails: see ADR 0010.
LONGEST_COMMAND = timedelta(seconds=10)

# Postgres may not learn that Suro gave a connection up, and would keep its locks. Its own limit ends
# a transaction that waits for the next command. It does not end one that waits for the rest of a
# command, because the driver sends a command in two parts. So each new connection ends those.
# The pooler of Supabase may drop `server_settings`, so these are statements.
_LIMIT_POSTGRES = """
SET application_name = 'suro';
SET idle_in_transaction_session_timeout = '{0}s';
"""
_END_STUCK = """
SELECT pg_terminate_backend(pid) FROM pg_stat_activity
WHERE application_name = 'suro' AND datname = current_database() AND usename = current_user
AND state = 'active' AND wait_event = 'ClientRead'
AND state_change < clock_timestamp() - interval '{0}s';
"""

# What undoes a transaction, in the `info` of its session.
_UNDO = "undo"


def refuse_inside_a_transaction() -> None:
    """Stops a wait for an outside service that holds a database connection."""
    if _transaction_is_open.get():
        raise RuntimeError("An outside service was called inside a transaction: see ADR 0010.")


# A write in the transaction that it gets.
type Work = Callable[[AsyncSession], Awaitable[None]]


def undo_if_commit_fails(db: AsyncSession, undo: Work) -> None:
    """Leaves with the transaction what undoes it, in a new transaction, when its commit fails.

    A commit that reports a failure can still be saved, so the undo must fit both cases.
    """
    db.info[_UNDO] = undo


class Database:
    """Suro's database. No connection opens until the first transaction."""

    def __init__(self, url: str, *, max_connections: int = 5) -> None:
        limit = LONGEST_COMMAND.total_seconds()
        self._engine = create_async_engine(
            url,
            pool_size=max_connections,
            max_overflow=0,
            # The last used one first, so that few requests meet one that went silent.
            pool_use_lifo=True,
            pool_timeout=10,
            # A failed write must not log the material's text.
            hide_parameters=True,
            # The first limit is for the opening of a connection.
            connect_args={"timeout": limit, "command_timeout": limit},
        )

        @event.listens_for(self._engine.sync_engine, "handle_error")
        def renew_all(context: ExceptionContext) -> None:
            # The other connections can be silent too, so the pool opens each one again before its
            # next use. SQLAlchemy does this by itself only for a connection that closed.
            if isinstance(context.original_exception, TimeoutError):
                context.invalidate_pool_on_disconnect = True

        # In place of `pool_pre_ping`, which lets a TimeoutError fail the request, and keeps the other
        # silent connections for the next ones.
        @event.listens_for(self._engine.sync_engine, "checkout")
        def check_before_use(connection: Any, *_: Any) -> None:
            try:
                connection.ping()
            except Exception as error:
                # The pool opens each connection again, and goes on with a new one.
                raise InvalidatePoolError from error

        @event.listens_for(self._engine.sync_engine, "connect")
        def limit_postgres(connection: Any, _: Any) -> None:
            # On the driver's own connection, because a rollback would undo a SET.
            async def run(driver: asyncpg.Connection) -> None:
                for command in (_LIMIT_POSTGRES, _END_STUCK):
                    try:
                        await driver.execute(command.format(limit))
                    except asyncpg.PostgresError:
                        # The connection works without it, and only a silent one keeps its locks.
                        log.warning(
                            "Postgres refused a limit of Suro: see ADR 0010.", exc_info=True
                        )

            connection.run_async(run)

        self._transactions = async_sessionmaker(self._engine, expire_on_commit=False)

    @asynccontextmanager
    async def transaction(self, *, snapshot: bool = False) -> AsyncGenerator[AsyncSession]:
        """Commits at the end of the block, and gives the connection back.

        With `snapshot`, every statement of the block sees the same moment of the database.
        Only for a block that reads: a write could fail on a write that another one committed.
        Never wait for an outside service inside the block: see ADR 0010.
        """
        undo: Work | None = None
        try:
            async with self._transactions.begin() as db:
                if snapshot:
                    # Before any statement. The pool sets the level back when it takes the
                    # connection back.
                    await db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
                token = _transaction_is_open.set(True)
                try:
                    yield db
                finally:
                    _transaction_is_open.reset(token)
                # Before this line, no commit was sent, so there is nothing to undo.
                undo = db.info.get(_UNDO)
        except BaseException:
            # Also for a cancelled request: its commit goes on.
            if undo is not None:
                await self._run_undo(undo)
            raise

    async def _run_undo(self, undo: Work) -> None:
        async def write() -> None:
            async with self.transaction() as db:
                await undo(db)

        await save(
            write,
            log,
            retry="Suro could not undo a claim whose commit failed. It tries again in %d s.",
            lost="Suro could not undo a claim whose commit failed. Its step expires by itself.",
        )

    async def close(self) -> None:
        await self._engine.dispose()
