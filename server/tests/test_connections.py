from collections.abc import Callable
from datetime import timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text, update

from suro import database as suro_database
from suro.database import Database
from suro.material.materials import lock_learner
from suro.models import Learner
from suro.outside import AiReply, AiRequest, OutsideServices
from suro.outside.storage import LocalStorage
from tests.silent_connection_support import CLAIM, Proxy, Silence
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


async def test_the_lock_of_a_silent_connection_ends_while_other_connections_are_open(
    empty_database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(suro_database, "LONGEST_COMMAND", timedelta(seconds=1))
    proxy = Proxy(empty_database._engine.url.render_as_string(hide_password=False))
    async with proxy.open():
        database = Database(proxy.url)
        try:
            async with database.transaction() as one, database.transaction() as other:
                await one.execute(text("SELECT 1"))
                await other.execute(text("SELECT 1"))
            # Postgres gets only the first part of the command, and waits for the rest.
            proxy.silence = Silence(CLAIM, arrives=True, hides_close=True)
            with pytest.raises(TimeoutError):
                async with database.transaction() as db:
                    await lock_learner(db)
                    await db.execute(update(Learner).values(step_started_at=None))

            async with database.transaction() as db:
                await lock_learner(db)
        finally:
            await database.close()
