"""The one boundary between Suro and every outside service, and the clock.

Add each new outside service here, so that a test can replace it.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

from suro.database import refuse_inside_a_transaction


class Ai(Protocol):
    async def reply(self, prompt: str) -> str: ...


class Clock(Protocol):
    def now(self) -> datetime: ...


@dataclass(frozen=True)
class OutsideServices:
    ai: Ai
    clock: Clock


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class ScriptedAi:
    """Gives the scripted replies in order, then repeats the last one. It calls nothing."""

    def __init__(self, *replies: str) -> None:
        self.replies = list(replies) or ["Hello from Suro."]

    async def reply(self, prompt: str) -> str:
        refuse_inside_a_transaction()
        return self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
