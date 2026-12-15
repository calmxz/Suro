from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine


class Database:
    """Suro's database. No connection opens until the first transaction."""

    def __init__(self, url: str, *, max_connections: int = 5) -> None:
        self._engine = create_async_engine(
            url, pool_size=max_connections, max_overflow=0, pool_timeout=10, pool_pre_ping=True
        )
        self._transactions = async_sessionmaker(self._engine, expire_on_commit=False)

    @asynccontextmanager
    async def transaction(self) -> AsyncGenerator[AsyncSession]:
        """Commits at the end of the block, and gives the connection back.

        Never wait for an outside service inside the block: see ADR 0010.
        """
        async with self._transactions.begin() as db:
            yield db

    async def close(self) -> None:
        await self._engine.dispose()
