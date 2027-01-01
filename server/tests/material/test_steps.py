import asyncio
import time
from datetime import timedelta
from functools import partial
from typing import Any

import httpx
import pytest
from sqlalchemy import select

from suro.database import Database
from suro.material import intake, materials
from suro.material.material_view import STEP_EXPIRY
from suro.models import Learner, Material
from suro.outside import OutsideServices
from suro.outside.storage import LocalStorage
from tests.support import (
    FixedClock,
    HeldAi,
    ScriptedAi,
    ai_reply,
    give_text,
    open_client,
    reading_json,
    reading_page,
    refuse,
)
from tests.teaching_support import lose_the_answer_to_the_next_commit, rows


async def test_two_requests_at_once_read_one_material(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi()
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:

        async def give(text: str) -> httpx.Response:
            return await client.post("/api/materials/text", json={"text": text})

        first, second = asyncio.create_task(give("Cells.")), asyncio.create_task(give("Food."))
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
    ai.scripts["reading_check"] = [
        RuntimeError("Something broke."),
        ai_reply(reading_json(reading_page(1))),
    ]

    failed = await client.post("/api/materials/text", json={"text": "Cells."})
    again = await client.post("/api/materials/text", json={"text": "Food."})

    assert (await client.get(f"/api/materials/{failed.json()['id']}")).json()["state"] == "failed"
    assert again.status_code == 202
    assert (await client.get(f"/api/materials/{again.json()['id']}")).json()["state"] == "ready"


@pytest.mark.usefixtures("fast_retries")
async def test_an_end_of_the_step_that_fails_once_still_saves_the_state_and_frees_the_owner(
    client: httpx.AsyncClient, empty_database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = materials.end_step
    failures = [partial(refuse, statement="UPDATE")]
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


@pytest.mark.usefixtures("fast_retries")
async def test_a_repeated_end_of_a_failed_reading_leaves_the_new_reading_of_the_material(
    empty_database: Database,
    clock: FixedClock,
    storage: LocalStorage,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    held = HeldAi("split")
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    ended, go_on = asyncio.Event(), asyncio.Event()
    real_save, real_copy = materials.save, storage.save

    async def fails_once(*_: Any) -> str:
        monkeypatch.setattr(storage, "save", real_copy)
        raise OSError("The disk is full.")

    async def repeats_once(write: Any, *args: Any, **kwargs: Any) -> None:
        # The commit succeeds and reports a failure, so the write runs again after a wait.
        monkeypatch.setattr(materials, "save", real_save)
        await write()
        ended.set()
        await go_on.wait()
        await write()

    monkeypatch.setattr(storage, "save", fails_once)
    monkeypatch.setattr(materials, "save", repeats_once)
    async with open_client(empty_database, outside) as client, asyncio.timeout(10):

        async def give() -> httpx.Response:
            return await client.post("/api/materials/text", json={"text": "Cells."})

        first = asyncio.create_task(give())
        await ended.wait()
        clock.time += timedelta(seconds=1)
        second = asyncio.create_task(give())
        await held.asked.wait()
        go_on.set()
        material = f"/api/materials/{(await first).json()['id']}"
        during = (await client.get(material)).json()["state"]
        held.release.set()
        await second
        after = (await client.get(material)).json()["state"]

    assert (during, after) == ("reading", "ready")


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
            session_name="Cells.",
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


async def test_a_material_whose_saved_claim_reports_a_failure_can_be_given_again(
    client: httpx.AsyncClient, empty_database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    lose_the_answer_to_the_next_commit(empty_database, monkeypatch)
    with pytest.raises(OSError, match="got lost"):
        await client.post("/api/materials/text", json={"text": "Cells."})
    [cut_off] = await rows(empty_database, Material)
    shown = (await client.get(f"/api/materials/{cut_off.id}")).json()["state"]

    material_id = await give_text(client, "Cells.")

    assert (shown, material_id) == ("failed", cut_off.id)
    assert (await client.get(f"/api/materials/{material_id}")).json()["state"] == "ready"


async def test_a_request_that_is_cancelled_during_its_commit_holds_no_step(
    client: httpx.AsyncClient, empty_database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    dialect = empty_database._engine.sync_engine.dialect
    real = dialect.do_commit
    given: list[asyncio.Task[httpx.Response]] = []

    def commit(connection: Any) -> None:
        if given:
            given.pop().cancel()
        real(connection)

    monkeypatch.setattr(dialect, "do_commit", commit)
    request = asyncio.create_task(client.post("/api/materials/text", json={"text": "Cells."}))
    given.append(request)
    with pytest.raises(asyncio.CancelledError):
        await request

    # The commit went on, so the claim was saved.
    assert len(await rows(empty_database, Material)) == 1
    assert (await rows(empty_database, Learner))[0].step_started_at is None
