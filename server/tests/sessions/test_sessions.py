"""The list of sessions: the names, a rename, the archive, and a material given again."""

import asyncio
from datetime import timedelta
from typing import Any

import httpx
import pytest

from suro.database import Database
from suro.material.materials import STEP_EXPIRY, lock_learner
from suro.models import FileToDelete, Material
from suro.outside import OutsideServices
from suro.outside.storage import LocalStorage
from suro.sessions import sessions
from tests.pdf_support import PICTURE, make_pdf
from tests.quiz_support import in_quiz, view
from tests.support import (
    FixedClock,
    HeldAi,
    ScriptedAi,
    ai_reply,
    checks_ended,
    give_pdf,
    give_text,
    open_client,
    reading_json,
    reading_page,
    saved_pages,
    spend,
    split_json,
    until_a_request_waits_for,
)
from tests.teaching_support import START, events, ready_material, rows, said, start_ended

SESSIONS = "/api/materials"
NAME = "/api/materials/{}/name"
ARCHIVED = "/api/materials/{}/archived"


async def listed(client: httpx.AsyncClient) -> list[dict[str, Any]]:
    return (await client.get(SESSIONS)).json()


async def rename(client: httpx.AsyncClient, material_id: int, name: str) -> httpx.Response:
    return await client.post(NAME.format(material_id), json={"name": name})


async def archive(
    client: httpx.AsyncClient, material_id: int, *, archived: bool = True
) -> httpx.Response:
    return await client.post(ARCHIVED.format(material_id), json={"archived": archived})


async def post_text(client: httpx.AsyncClient, text: str = "Cells.") -> dict[str, Any]:
    response = await client.post("/api/materials/text", json={"text": text})
    assert response.status_code == 202
    return response.json()


async def test_the_list_shows_each_session_the_newest_first(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    assert await listed(client) == []
    ai.replies = [ai_reply(split_json(session_name="How cells work"))]
    ai.scripts["reading_check"] = [
        ai_reply(reading_json(reading_page(1))),
        RuntimeError("It broke."),
    ]

    first = await give_text(client, "Cells make energy.")
    clock.time += timedelta(days=1)
    second = await give_text(client, "Food has energy.")

    assert await listed(client) == [
        {
            "id": second,
            "session_name": "Food has energy.",
            "state": "failed",
            "archived": False,
            "complete": False,
            "created_at": "2026-01-02T00:00:00Z",
        },
        {
            "id": first,
            "session_name": "How cells work",
            "state": "ready",
            "archived": False,
            "complete": False,
            "created_at": "2026-01-01T00:00:00Z",
        },
    ]


async def test_two_sessions_are_in_progress_and_each_keeps_its_place(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    in_a_quiz = await in_quiz(client, ai)
    in_teaching = await ready_material(client, ai)
    await start_ended(client, in_teaching)

    assert (await view(client, in_a_quiz))["state"] == "quiz"
    assert (await view(client, in_teaching))["state"] == "teaching"
    assert [session["id"] for session in await listed(client)] == [in_teaching, in_a_quiz]


async def name_while_reading(
    database: Database,
    clock: FixedClock,
    storage: LocalStorage,
    request: dict[str, Any],
) -> str:
    held = HeldAi()
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(database, outside) as client:
        give = asyncio.create_task(client.post(**request))
        async with asyncio.timeout(5):
            await held.asked.wait()
        [session] = await listed(client)
        held.release.set()
        await give
    return session["session_name"]


@pytest.mark.parametrize(
    ("file_name", "name"),
    [
        ("Biology  notes.PDF", "Biology notes"),
        ("C:\\school\\cells.pdf", "cells"),
        (".pdf", "PDF"),
        ("x" * 300 + ".pdf", "x" * 100),
    ],
)
async def test_a_pdf_has_the_name_of_its_file_until_suro_has_read_it(
    empty_database: Database, clock: FixedClock, storage: LocalStorage, file_name: str, name: str
) -> None:
    file = (file_name, make_pdf(1), "application/pdf")
    request = {"url": "/api/materials/pdf", "files": {"file": file}}

    assert await name_while_reading(empty_database, clock, storage, request) == name


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("\n  Cells make\nenergy from the food they eat.", "Cells make energy from the food"),
        ("x" * 5000, "x" * 100),
        # A reader sees nothing in the part that fits in a name.
        ("\u200d" * 100 + "cells", "Text"),
        ("\u061cCells make energy.", "Cells make energy."),
        # A soft hyphen of a PDF, and a mark for the direction of the text.
        ("\u200ePhoto\u00adsynthesis makes sugar.", "Photosynthesis makes sugar."),
        # The flag of Scotland, and a sign of the Quran: a reader sees them.
        (
            "\U0001f3f4\U000e0067\U000e0062\U000e0073\U000e0063\U000e0074\U000e007f 5\u06dd",
            "\U0001f3f4\U000e0067\U000e0062\U000e0073\U000e0063\U000e0074\U000e007f 5\u06dd",
        ),
        # The joiner of an emoji stays.
        ("Cells \U0001f469\u200d\U0001f52c", "Cells \U0001f469\u200d\U0001f52c"),
    ],
)
async def test_a_text_has_its_first_words_as_its_name_until_suro_has_read_it(
    empty_database: Database, clock: FixedClock, storage: LocalStorage, text: str, name: str
) -> None:
    request = {"url": "/api/materials/text", "json": {"text": text}}

    assert await name_while_reading(empty_database, clock, storage, request) == name


async def test_a_text_with_no_character_for_a_name_still_has_a_name(
    client: httpx.AsyncClient,
) -> None:
    await give_text(client, "\u0000 \u0007")

    [session] = await listed(client)
    assert (session["state"], session["session_name"]) == ("unreadable", "Text")


async def test_a_split_with_no_name_keeps_the_first_name(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.replies = [ai_reply(split_json(session_name=" \n"))]

    await give_text(client, "Cells make energy.")

    [session] = await listed(client)
    assert session["session_name"] == "Cells make energy."


async def test_the_learner_renames_a_session(client: httpx.AsyncClient) -> None:
    material_id = await give_text(client)

    response = await rename(client, material_id, "  My   cells\n")

    assert response.status_code == 200
    assert response.json() == await listed(client)
    assert [session["session_name"] for session in response.json()] == ["My cells"]
    shown = (await client.get(f"/api/materials/{material_id}")).json()
    assert shown["session_name"] == "My cells"


async def test_a_name_from_the_learner_during_the_reading_stays_after_it(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi()
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        give = asyncio.create_task(post_text(client))
        async with asyncio.timeout(5):
            await held.asked.wait()
        [session] = await listed(client)
        renamed = await rename(client, session["id"], "My cells")
        held.release.set()
        await give
        [after] = await listed(client)

    assert renamed.status_code == 200
    assert (after["state"], after["session_name"]) == ("ready", "My cells")


@pytest.mark.parametrize(
    ("name", "status", "detail"),
    [
        (" \n\t ", 400, sessions.NO_NAME),
        ("\u0000", 400, sessions.NO_NAME),
        ("\u200b \u200d", 400, sessions.NO_NAME),
        ("x" * 101, 413, sessions.TOO_LONG_NAME[1]),
        ("x" * 5000, 413, sessions.TOO_LONG_NAME[1]),
    ],
)
async def test_an_empty_name_or_one_that_is_too_long_is_refused(
    client: httpx.AsyncClient, name: str, status: int, detail: str
) -> None:
    material_id = await give_text(client)

    response = await rename(client, material_id, name)

    assert (response.status_code, response.json()["detail"]) == (status, detail)
    assert [s["session_name"] for s in await listed(client)] == ["The test material"]


async def test_an_archived_session_keeps_everything_and_comes_back(
    client: httpx.AsyncClient, ai: ScriptedAi, empty_database: Database
) -> None:
    material_id = await in_quiz(client, ai)
    before = await view(client, material_id)

    archived = await archive(client, material_id)

    assert [session["archived"] for session in archived.json()] == [True]
    assert await rows(empty_database, FileToDelete) == []
    assert ai.deleted == []

    back = await archive(client, material_id, archived=False)

    assert [session["archived"] for session in back.json()] == [False]
    assert await view(client, material_id) == before


async def test_an_unknown_session_cannot_be_renamed_or_archived(client: httpx.AsyncClient) -> None:
    unknown = await give_text(client) + 1

    assert (await rename(client, unknown, "Name")).status_code == 404
    assert (await archive(client, unknown)).status_code == 404


async def test_a_material_given_again_continues_its_session_and_pays_nothing(
    client: httpx.AsyncClient, ai: ScriptedAi, empty_database: Database, clock: FixedClock
) -> None:
    pdf = make_pdf(4)
    first = await give_pdf(client, pdf)
    asked = len(ai.requests)
    # The learner can come back to a session also when the budget is used up.
    await spend(empty_database, "20", clock.now())

    file = {"file": ("another name.pdf", pdf, "application/pdf")}
    again = await client.post("/api/materials/pdf", files=file)

    assert (again.status_code, again.json()) == (202, {"id": first, "given_before": True})
    assert (len(ai.requests), len(ai.uploads)) == (asked, 1)
    assert [s["session_name"] for s in await listed(client)] == ["The test material"]


async def test_a_new_material_was_not_given_before(client: httpx.AsyncClient) -> None:
    first = await post_text(client, "Cells.")
    # Other bytes are another material.
    second = await post_text(client, "Cells. ")

    assert (first["given_before"], second["given_before"]) == (False, False)
    assert first["id"] != second["id"]


async def test_a_text_with_the_bytes_of_a_pdf_is_another_material(
    client: httpx.AsyncClient,
) -> None:
    pdf = make_pdf(1)
    as_pdf = await give_pdf(client, pdf)

    as_text = await post_text(client, pdf.decode())

    assert (as_text["given_before"], as_text["id"] == as_pdf) == (False, False)


async def test_an_archived_material_given_again_comes_back(client: httpx.AsyncClient) -> None:
    material_id = await give_text(client)
    await archive(client, material_id)

    again = await post_text(client)

    assert again == {"id": material_id, "given_before": True}
    assert [session["archived"] for session in await listed(client)] == [False]


async def test_a_material_of_a_deleted_session_starts_a_new_session(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    deleted = await give_text(client)
    await client.delete(f"/api/materials/{deleted}")

    again = await post_text(client)

    assert (again["given_before"], again["id"] == deleted) == (False, False)
    assert ai.jobs().count("split") == 2


async def test_two_gives_of_one_material_at_once_make_one_session_and_one_reading(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi()
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        first, second = (asyncio.create_task(post_text(client)) for _ in range(2))
        async with asyncio.timeout(5):
            done, _ = await asyncio.wait([first, second], return_when=asyncio.FIRST_COMPLETED)
        known = done.pop().result()
        held.release.set()
        replies = await asyncio.gather(first, second)

    assert known["given_before"] is True
    assert replies[0]["id"] == replies[1]["id"]
    assert held.jobs() == ["reading_check", "split"]


async def test_a_material_whose_reading_failed_is_read_again_in_its_session(
    client: httpx.AsyncClient, ai: ScriptedAi, empty_database: Database, storage: LocalStorage
) -> None:
    ai.scripts["reading_check"] = [
        RuntimeError("The reading failed."),
        ai_reply(reading_json(reading_page(1))),
    ]
    first = await give_text(client, "Cells make energy.")
    await rename(client, first, "My cells")
    await archive(client, first)

    again = await post_text(client, "Cells make energy.")

    assert again == {"id": first, "given_before": True}
    [session] = await listed(client)
    assert (session["state"], session["session_name"]) == ("ready", "My cells")
    assert session["archived"] is False
    assert ai.jobs() == ["reading_check", "reading_check", "split"]
    assert [page.number for page in await saved_pages(empty_database)] == [1]
    # The files of the first reading are gone, and the ones of the second stay.
    assert ai.deleted == ["file_scripted_1"]
    async with empty_database.transaction() as db:
        material = await db.get_one(Material, first)
    assert material.file_id == "file_scripted_2"
    assert [str(copy) for copy in storage.folder.iterdir()] == [material.copy_path]


async def test_a_material_whose_reading_was_cut_off_is_read_again_after_the_step_expired(
    client: httpx.AsyncClient, empty_database: Database, clock: FixedClock
) -> None:
    material_id = await give_text(client)
    async with empty_database.transaction() as db:
        (await db.get_one(Material, material_id)).status = "reading"

    during = await post_text(client)
    still = (await listed(client))[0]["state"]
    clock.time += STEP_EXPIRY
    after = await post_text(client)

    assert (during["id"], still) == (material_id, "reading")
    assert after == {"id": material_id, "given_before": True}
    assert (await listed(client))[0]["state"] == "ready"


async def test_a_second_reading_checks_the_budget(
    client: httpx.AsyncClient, ai: ScriptedAi, empty_database: Database, clock: FixedClock
) -> None:
    ai.scripts["reading_check"] = [RuntimeError("The reading failed.")]
    await give_text(client)
    await spend(empty_database, "20", clock.now())

    again = await client.post("/api/materials/text", json={"text": "Cells."})

    assert again.status_code == 429
    assert (await listed(client))[0]["state"] == "failed"
    assert (ai.jobs(), ai.deleted) == (["reading_check"], [])


async def test_a_material_that_suro_cannot_read_waits_and_is_not_read_again(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    pdf = make_pdf([PICTURE])
    first = await give_pdf(client, pdf)

    again = await give_pdf(client, pdf)

    assert again == first
    assert (await listed(client))[0]["state"] == "unreadable_pages"
    assert ai.requests == []


async def test_a_reply_keeps_running_in_one_session_while_the_learner_archives_another(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi("tutor")
    held.scripts["tutor"] = [said()]
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        other = await give_text(client)
        material_id = await ready_material(client, held)
        start = asyncio.create_task(client.post(START.format(material_id)))
        async with asyncio.timeout(5):
            await held.asked.wait()
        archived = await archive(client, other)
        held.release.set()
        replied = events(await start)
        await checks_ended()

    assert archived.status_code == 200
    assert replied[-1]["type"] == "replied"
    assert len(replied[-1]["teaching"]["turns"]) == 1


@pytest.mark.usefixtures("fast_retries")
async def test_a_reading_that_ends_during_a_rename_takes_the_locks_in_the_same_order(
    empty_database: Database,
    clock: FixedClock,
    storage: LocalStorage,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    saving, go_on = asyncio.Event(), asyncio.Event()

    async def fails(name: str, data: bytes) -> str:
        saving.set()
        await go_on.wait()
        raise OSError("The disk is full.")

    # The reading fails before any AI call, so the end of the step is its next write.
    monkeypatch.setattr(storage, "save", fails)
    outside = OutsideServices(ai=ScriptedAi(), clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        give = asyncio.create_task(post_text(client))
        async with asyncio.timeout(5):
            await saving.wait()
        [session] = await listed(client)
        # The rename locks the learner, and then writes the material.
        async with empty_database.transaction() as db:
            await lock_learner(db)
            go_on.set()
            await until_a_request_waits_for(db)
            (await db.get_one(Material, session["id"])).session_name = "My cells"
        await give
        [after] = await listed(client)

    assert (after["state"], after["session_name"]) == ("failed", "My cells")
    assert "deadlock" not in caplog.text
