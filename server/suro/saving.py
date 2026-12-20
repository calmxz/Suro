"""A database write that tries again when the database fails."""

import asyncio
import logging
from collections.abc import Awaitable, Callable

# Seconds between the tries of a write, when the database fails.
RETRY_WAITS = (1, 2, 4)


class Lost:
    """The result of a write that failed at each try."""


LOST = Lost()


async def save[T](
    write: Callable[[], Awaitable[T]],
    log: logging.Logger,
    *,
    retry: str,
    lost: str,
    retry_args: tuple[object, ...] = (),
    lost_args: tuple[object, ...] = (),
) -> T | Lost:
    """Runs the write, and returns its value, or LOST after the last try. Only a cancellation
    can escape.

    After each failure it logs the warning retry, with retry_args and then the wait. After the
    last failure it logs the error lost, with lost_args. A write opens its own transaction, so the
    wait is outside of it: see ADR 0010.
    """
    waits = iter(RETRY_WAITS)
    while True:
        try:
            return await write()
        except Exception:
            if (wait := next(waits, None)) is None:
                log.exception(lost, *lost_args)
                return LOST
            log.warning(retry, *retry_args, wait, exc_info=True)
            await asyncio.sleep(wait)
