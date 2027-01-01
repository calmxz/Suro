from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from suro.database import Database
from suro.outside import AiReply, AiRequest, OutsideServices
from suro.outside.storage import LocalStorage
from tests.support import FixedClock, ScriptedAi, open_client, prepare_test_database

pytestmark = pytest.mark.database


class AskingAi(ScriptedAi):
    """Sends another request to Suro's API while it replies."""

    client: httpx.AsyncClient
    answer: httpx.Response

    async def send(
        self, request: AiRequest, on_text: Callable[[str], None] | None = None
    ) -> AiReply:
        self.answer = await self.client.post("/api/materials/text", json={"text": "More."})
        return await super().send(request, on_text)


async def test_no_database_connection_is_held_during_an_ai_reply(tmp_path: Path) -> None:
    # With one connection, the other request reaches the database only if the step holds none.
    database = Database(await prepare_test_database("suro_connections_test"), max_connections=1)
    ai = AskingAi()
    outside = OutsideServices(ai=ai, clock=FixedClock(), storage=LocalStorage(tmp_path))
    try:
        async with open_client(database, outside) as client:
            ai.client = client
            reply = await client.post("/api/materials/text", json={"text": "Cells."})
    finally:
        await database.close()

    assert reply.status_code == 202
    assert ai.answer.status_code == 409
