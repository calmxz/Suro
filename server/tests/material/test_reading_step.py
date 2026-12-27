"""The step that the screen names while Suro reads a material."""

import asyncio

import httpx
import pytest

from suro.database import Database
from suro.material import materials
from suro.material.material_view import STEP_EXPIRY
from suro.outside import OutsideServices
from suro.outside.storage import LocalStorage
from tests.quiz_support import REFUSED
from tests.review_support import material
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


@pytest.mark.parametrize(
    ("job", "step"),
    [
        ("reading_check", "checking_pages"),
        ("reading_check_again", "checking_pages"),
        ("split", "writing_objectives"),
    ],
)
async def test_a_material_names_the_step_of_its_reading_until_it_is_ready(
    empty_database: Database, clock: FixedClock, storage: LocalStorage, job: str, step: str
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

    assert (during["state"], during["step"]) == ("reading", step)
    assert (after["state"], after["step"]) == ("ready", None)


async def test_a_second_try_of_a_refused_split_only_writes_the_objectives(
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

    assert (refused["state"], refused["step"]) == ("refused", None)
    assert (during["state"], during["step"]) == ("reading", "writing_objectives")


async def test_a_first_split_that_a_server_stop_cut_off_waits_for_a_second_try_of_only_the_split(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi("split")
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client, asyncio.timeout(10):
        given = asyncio.create_task(give_text(client))
        await held.asked.wait()
        [session] = (await client.get("/api/materials")).json()
        # The held split has not ended when its time is over, as after a server stop.
        clock.time += STEP_EXPIRY
        cut_off = await material(client, session["id"])
        held.release.set()
        await given

    assert (cut_off["state"], cut_off["step"]) == ("refused", None)


async def test_a_step_that_the_database_does_not_record_keeps_the_paid_reading(
    client: httpx.AsyncClient, ai: ScriptedAi, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(materials, "mark_splitting", refuse)

    material_id = await give_text(client)

    assert (await material(client, material_id))["state"] == "ready"
    assert ai.jobs() == ["reading_check", "split"]


@pytest.mark.parametrize(("words", "is_long"), [(5000, False), (5001, True)])
async def test_only_a_material_of_more_than_ten_pages_is_long(
    client: httpx.AsyncClient, words: int, is_long: bool
) -> None:
    material_id = await give_text(client, "cells " * words)

    assert (await material(client, material_id))["is_long"] == is_long
