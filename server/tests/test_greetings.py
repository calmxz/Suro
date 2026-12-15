from datetime import UTC, datetime

import httpx
from sqlalchemy import select

from suro.database import Database
from suro.models import Greeting
from suro.outside import ScriptedAi
from tests.support import FixedClock


async def test_a_greeting_is_answered_and_saved(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    ai.replies = ["Hello from the script."]
    clock.time = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)

    response = await client.post("/api/greetings")

    assert response.status_code == 201
    reply = response.json()
    assert reply["text"] == "Hello from the script."
    assert reply["created_at"] == "2026-01-02T03:04:05Z"

    async with empty_database.transaction() as db:
        saved = (await db.scalars(select(Greeting))).one()
    assert saved.id == reply["id"]
    assert saved.text == "Hello from the script."
    assert saved.created_at == datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
