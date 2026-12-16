import asyncio
from datetime import timedelta

import httpx
from sqlalchemy import select

from suro.database import Database
from suro.materials import STEP_EXPIRY
from suro.models import Learner, Material
from suro.outside import AiReply, AiRequest, LocalStorage, OutsideServices
from tests.support import FixedClock, ScriptedAi, ai_reply, open_client


class HeldAi(ScriptedAi):
    """Replies only when the test lets it."""

    def __init__(self) -> None:
        super().__init__()
        self.release = asyncio.Event()

    async def send(self, request: AiRequest) -> AiReply:
        reply = await super().send(request)
        await self.release.wait()
        return reply


async def test_two_requests_at_once_make_one_ai_call(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi()
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:

        async def give() -> httpx.Response:
            return await client.post("/api/materials/text", json={"text": "Cells."})

        first, second = asyncio.create_task(give()), asyncio.create_task(give())
        async with asyncio.timeout(5):
            done, _ = await asyncio.wait([first, second], return_when=asyncio.FIRST_COMPLETED)
        refused = done.pop().result()
        held.release.set()
        replies = await asyncio.gather(first, second)

    assert sorted(reply.status_code for reply in replies) == [202, 409]
    assert refused.status_code == 409
    assert "still working on your other material" in refused.json()["detail"]
    assert len(held.requests) == 1


async def test_a_failed_step_frees_the_owner(client: httpx.AsyncClient, ai: ScriptedAi) -> None:
    ai.replies = [RuntimeError("Something broke."), ai_reply()]

    failed = await client.post("/api/materials/text", json={"text": "Cells."})
    again = await client.post("/api/materials/text", json={"text": "Cells."})

    assert (await client.get(f"/api/materials/{failed.json()['id']}")).json()["state"] == "failed"
    assert again.status_code == 202
    assert (await client.get(f"/api/materials/{again.json()['id']}")).json()["state"] == "ready"


async def test_a_step_that_a_server_stop_cut_off_expires_and_frees_the_owner(
    client: httpx.AsyncClient, empty_database: Database, clock: FixedClock
) -> None:
    # A server stop leaves the step and the material as they were when it started.
    started = clock.now()
    async with empty_database.transaction() as db:
        learner = (await db.scalars(select(Learner))).one()
        learner.step_started_at = started
        material = Material(
            learner_id=learner.id, kind="text", page_count=1, status="reading", created_at=started
        )
        db.add(material)
    cut_off = f"/api/materials/{material.id}"

    clock.time = started + STEP_EXPIRY - timedelta(seconds=1)
    still_held = await client.post("/api/materials/text", json={"text": "Cells."})
    still_reading = (await client.get(cut_off)).json()["state"]
    clock.time = started + STEP_EXPIRY
    freed = await client.post("/api/materials/text", json={"text": "Cells."})

    assert (still_held.status_code, still_reading) == (409, "reading")
    assert freed.status_code == 202
    assert (await client.get(cut_off)).json()["state"] == "failed"
