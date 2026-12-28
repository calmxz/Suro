"""What the screen says that Suro does while Suro reads a material."""

import asyncio
from pathlib import Path
from typing import Any

import httpx
import pytest

from suro.database import Database
from suro.material import material_reading, materials
from suro.material.material_view import STEP_EXPIRY
from suro.outside import BROKEN_OFF, AiRequest, OutsideServices
from suro.outside.storage import LocalStorage
from suro.saving import save
from tests.pdf_support import PICTURE
from tests.quiz_support import REFUSED
from tests.review_support import material
from tests.support import (
    FixedClock,
    HeldAi,
    Scripted,
    ScriptedAi,
    ai_reply,
    give_pdf,
    give_text,
    open_client,
    reading_json,
    reading_page,
    refuse,
)


@pytest.mark.parametrize(
    ("job", "activity"),
    [
        ("reading_check", "checking_pages"),
        ("reading_check_again", "checking_pages"),
        ("split", "writing_objectives"),
    ],
)
async def test_a_material_says_what_suro_does_until_it_is_ready(
    empty_database: Database, clock: FixedClock, storage: LocalStorage, job: str, activity: str
) -> None:
    held = HeldAi(job)
    # Code does not find this name in the text, so Suro reads the page again.
    held.scripts["reading_check"] = [ai_reply(reading_json(reading_page(1, names=["Darwin"])))]
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client, asyncio.timeout(10):
        given = asyncio.create_task(give_text(client))
        await held.asked.wait()
        [session] = (await client.get("/api/materials")).json()
        during = await material(client, session["id"])
        held.release.set()
        after = await material(client, await given)

    assert (during["state"], during["activity"]) == ("reading", activity)
    assert (after["state"], after["activity"]) == ("ready", None)


async def test_a_second_try_of_a_refused_split_says_that_suro_writes_the_objectives(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi("split")
    held.replies = [REFUSED, ai_reply()]
    held.release.set()
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client, asyncio.timeout(10):
        material_id = await give_text(client)
        refused = await material(client, material_id)
        held.release.clear()
        held.asked.clear()
        again = asyncio.create_task(client.post(f"/api/materials/{material_id}/split-again"))
        await held.asked.wait()
        during = await material(client, material_id)
        held.release.set()
        await again

    assert (refused["state"], refused["activity"]) == ("refused", None)
    assert (during["state"], during["activity"]) == ("reading", "writing_objectives")


@pytest.mark.usefixtures("fast_retries")
async def test_a_split_that_the_database_does_not_record_still_runs(
    client: httpx.AsyncClient, ai: ScriptedAi, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(material_reading, "mark_splitting", refuse)

    material_id = await give_text(client)

    assert (await material(client, material_id))["state"] == "ready"
    assert ai.jobs() == ["reading_check", "split"]


@pytest.mark.parametrize(("words", "is_long"), [(5000, False), (5001, True)])
async def test_only_a_material_of_more_than_ten_pages_is_long(
    client: httpx.AsyncClient, words: int, is_long: bool
) -> None:
    material_id = await give_text(client, "cells " * words)

    assert (await material(client, material_id))["is_long"] == is_long


async def save_until_the_server_stops(write: Any, *args: Any, **kwargs: Any) -> None:
    """A server that stops during the split saves no end of the step, and all before it."""
    if "end the step" not in kwargs["retry"]:
        await save(write, *args, **kwargs)


async def cut_off_in_the_split(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock, monkeypatch: pytest.MonkeyPatch
) -> int:
    """A material whose first split a server stop cut off, after its step expired."""
    ai.replies = [ai_reply("", stop_reason=BROKEN_OFF), ai_reply()]
    with monkeypatch.context() as patch:
        patch.setattr(materials, "save", save_until_the_server_stops)
        material_id = await give_text(client)
    clock.time += STEP_EXPIRY
    return material_id


async def test_a_material_of_which_suro_reads_at_most_ten_pages_is_not_long(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi("reading_check")
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client, asyncio.timeout(10):
        material_id = await give_pdf(client, ["Cells make energy from food.", *[PICTURE] * 11])
        continued = asyncio.create_task(client.post(f"/api/materials/{material_id}/continue"))
        await held.asked.wait()
        during = await material(client, material_id)
        held.release.set()
        await continued

    assert (during["state"], len(during["unreadable_pages"])) == ("reading", 11)
    assert during["is_long"] is False


class HeldStorage(LocalStorage):
    """Holds each save until the test lets it go on."""

    def __init__(self, folder: Path) -> None:
        super().__init__(folder)
        self.asked, self.release = asyncio.Event(), asyncio.Event()

    async def save(self, name: str, data: bytes) -> str:
        self.asked.set()
        await self.release.wait()
        return await super().save(name, data)


@pytest.mark.parametrize(("pictures", "is_long"), [(9, False), (10, True)])
async def test_all_pages_count_until_suro_knows_which_ones_it_can_read(
    empty_database: Database,
    ai: ScriptedAi,
    clock: FixedClock,
    tmp_path: Path,
    pictures: int,
    is_long: bool,
) -> None:
    held = HeldStorage(tmp_path)
    outside = OutsideServices(ai=ai, clock=clock, storage=held)
    async with open_client(empty_database, outside) as client, asyncio.timeout(10):
        given = asyncio.create_task(
            give_pdf(client, ["Cells make energy from food.", *[PICTURE] * pictures])
        )
        await held.asked.wait()
        [session] = (await client.get("/api/materials")).json()
        during = await material(client, session["id"])
        held.release.set()
        after = await material(client, await given)

    assert (during["state"], after["state"]) == ("reading", "unreadable_pages")
    assert (during["is_long"], after["is_long"]) == (is_long, False)


@pytest.mark.usefixtures("fast_retries")
async def test_a_refused_record_of_the_split_and_a_server_stop_do_not_pay_for_the_reading_again(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = material_reading.mark_splitting
    failures = [refuse]
    monkeypatch.setattr(
        material_reading,
        "mark_splitting",
        lambda *args: (failures.pop() if failures else real)(*args),
    )

    material_id = await cut_off_in_the_split(client, ai, clock, monkeypatch)
    expired = await material(client, material_id)
    await give_text(client)

    assert failures == []
    assert (expired["state"], ai.jobs().count("reading_check")) == ("refused", 1)


class TwoReadingsAi(ScriptedAi):
    """Holds each reading check until the test lets that one go on, and holds every split."""

    def __init__(self) -> None:
        super().__init__()
        self.asked = [asyncio.Event(), asyncio.Event()]
        self.release = [asyncio.Event(), asyncio.Event()]
        self.split_asked, self.split_release = asyncio.Event(), asyncio.Event()

    async def next_reply(self, request: AiRequest) -> Scripted:
        reply = await super().next_reply(request)
        if request.job == "split":
            self.split_asked.set()
            await self.split_release.wait()
        else:
            number = self.jobs().count("reading_check") - 1
            self.asked[number].set()
            await self.release[number].wait()
        return reply


async def test_an_expired_reading_that_goes_on_does_not_change_the_step_of_the_new_reading(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = TwoReadingsAi()
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client, asyncio.timeout(10):
        old = asyncio.create_task(give_text(client))
        await held.asked[0].wait()
        clock.time += STEP_EXPIRY
        new = asyncio.create_task(give_text(client))
        await held.asked[1].wait()
        [session] = (await client.get("/api/materials")).json()
        before = await material(client, session["id"])
        held.release[0].set()
        await held.split_asked.wait()
        # The new reading is still in its reading check.
        during = await material(client, session["id"])
        clock.time += STEP_EXPIRY
        cut_off = await material(client, session["id"])
        held.release[1].set()
        held.split_release.set()
        await asyncio.gather(old, new)

    assert (before["state"], before["activity"]) == ("reading", "checking_pages")
    assert (during["activity"], cut_off["state"]) == ("checking_pages", "failed")


async def test_a_second_try_of_a_first_split_that_a_server_stop_cut_off_only_splits(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    material_id = await cut_off_in_the_split(client, ai, clock, monkeypatch)
    again = await client.post(f"/api/materials/{material_id}/split-again")

    assert again.status_code == 202
    assert (await material(client, material_id))["state"] == "ready"
    assert ai.jobs() == ["reading_check", "split", "split"]
