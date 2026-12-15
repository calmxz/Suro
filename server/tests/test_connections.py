import asyncio

import httpx

from suro.app import create_app
from suro.database import Database
from suro.outside import OutsideServices
from tests.support import FixedClock, prepare_test_database


class MeetingAi:
    """Replies only when two requests wait for it at the same moment."""

    def __init__(self) -> None:
        self._both_waiting = asyncio.Barrier(2)

    async def reply(self, prompt: str) -> str:
        async with asyncio.timeout(3):
            await self._both_waiting.wait()
        return "Hello."


async def test_no_database_connection_is_held_during_an_ai_reply() -> None:
    # With one connection, the second request gets to the AI only if the first one holds none.
    database = Database(await prepare_test_database("suro_connections_test"), max_connections=1)
    outside = OutsideServices(ai=MeetingAi(), clock=FixedClock())
    app = create_app(database, outside, web_origin="http://web.test")
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://suro.test") as client:
            replies = await asyncio.gather(
                client.post("/api/greetings"), client.post("/api/greetings")
            )
    finally:
        await database.close()

    assert [reply.status_code for reply in replies] == [201, 201]
