from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from contextvars import ContextVar

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

_transaction_is_open: ContextVar[bool] = ContextVar("transaction_is_open", default=False)


def refuse_inside_a_transaction() -> None:
    """Stops a wait for an outside service that holds a database connection."""
    if _transaction_is_open.get():
        raise RuntimeError("An outside service was called inside a transaction: see ADR 0010.")


class Database:
    """Suro's database. No connection opens until the first transaction."""

    def __init__(self, url: str, *, max_connections: int = 5) -> None:
        self._engine = create_async_engine(
            url,
            pool_size=max_connections,
            max_overflow=0,
            pool_timeout=10,
            pool_pre_ping=True,
            # A failed write must not log the material's text.
            hide_parameters=True,
        )
        self._transactions = async_sessionmaker(self._engine, expire_on_commit=False)

    @asynccontextmanager
    async def transaction(self, *, snapshot: bool = False) -> AsyncGenerator[AsyncSession]:
        """Commits at the end of the block, and gives the connection back.

        With `snapshot`, every statement of the block sees the same moment of the database.
        Only for a block that reads: a write could fail on a write that another one committed.
        Never wait for an outside service inside the block: see ADR 0010.
        """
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

    async def close(self) -> None:
        await self._engine.dispose()
