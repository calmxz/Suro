import asyncio
import time
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError

from suro import intake, materials
from suro.database import Database
from suro.materials import STEP_EXPIRY
from suro.models import Learner, Material
from suro.outside import OutsideServices
from suro.outside.storage import LocalStorage
from tests.support import FixedClock, HeldAi, ScriptedAi, ai_reply, give_text, open_client


def refuse(*_: object) -> None:
    raise DBAPIError("UPDATE", {}, ValueError("The database refuses the value."))


async def test_two_requests_at_once_read_one_material(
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
    assert held.jobs() == ["reading_check", "split"]


async def test_a_failed_step_frees_the_owner(client: httpx.AsyncClient, ai: ScriptedAi) -> None:
    ai.replies = [RuntimeError("Something broke."), ai_reply()]

    failed = await client.post("/api/materials/text", json={"text": "Cells."})
    again = await client.post("/api/materials/text", json={"text": "Cells."})

    assert (await client.get(f"/api/materials/{failed.json()['id']}")).json()["state"] == "failed"
    assert again.status_code == 202
    assert (await client.get(f"/api/materials/{again.json()['id']}")).json()["state"] == "ready"


async def test_an_end_of_the_step_that_fails_once_still_saves_the_state_and_frees_the_owner(
    client: httpx.AsyncClient, empty_database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(materials, "END_RETRY_WAITS", (0, 0, 0))
    real = materials.end_step
    failures = [refuse]
    monkeypatch.setattr(
        materials, "end_step", lambda *args: (failures.pop() if failures else real)(*args)
    )

    material_id = await give_text(client)
    async with empty_database.transaction() as db:
        status = (await db.get_one(Material, material_id)).status
        step_started_at = (await db.scalars(select(Learner))).one().step_started_at
    again = await client.post("/api/materials/text", json={"text": "Cells."})

    assert status == "ready"
    assert step_started_at is None
    assert again.status_code == 202


async def test_a_step_that_a_server_stop_cut_off_expires_and_frees_the_owner(
    client: httpx.AsyncClient, empty_database: Database, clock: FixedClock
) -> None:
    # A server stop leaves the step and the material as they were when it started.
    started = clock.now()
    async with empty_database.transaction() as db:
        learner = (await db.scalars(select(Learner))).one()
        learner.step_started_at = started
        material = Material(
            learner_id=learner.id,
            kind="text",
            page_count=1,
            status="reading",
            created_at=started,
            step_started_at=started,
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


async def test_the_server_answers_while_it_reads_a_text_of_the_largest_size(
    client: httpx.AsyncClient,
) -> None:
    longest = 0.0

    async def measure_the_longest_wait() -> None:
        nonlocal longest
        while True:
            start = time.perf_counter()
            await asyncio.sleep(0.01)
            longest = max(longest, time.perf_counter() - start)

    words = "cell " * (intake.SIZE_LIMIT // 5)
    measure = asyncio.create_task(measure_the_longest_wait())
    material_id = await give_text(client, words)
    measure.cancel()

    assert (await client.get(f"/api/materials/{material_id}")).json()["state"] == "ready"
    assert longest < 2
