import asyncio
import io
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from pypdf import PdfReader
from pypdf.generic import StreamObject
from sqlalchemy import select

from suro.database import Database
from suro.materials import STEP_EXPIRY
from suro.models import Material
from suro.outside import LocalStorage, OutsideServices
from tests.support import (
    PICTURE,
    FixedClock,
    HeldAi,
    ScriptedAi,
    give_pdf,
    make_pdf,
    open_client,
    pdf_from,
    pdf_stream,
    spend,
    text_page,
)

PAUSED = ["Cells make energy from food.", PICTURE, "Cells need oxygen."]


def everything_in(pdf: bytes) -> bytes:
    """The bytes of a PDF, and the decoded data of each of its streams."""
    reader = PdfReader(io.BytesIO(pdf))
    numbers = [n for table in reader.xref.values() for n in table] + list(reader.xref_objStm)
    objects = [reader.get_object(n) for n in numbers]
    return pdf + b"".join(o.get_data() for o in objects if isinstance(o, StreamObject))


async def continue_material(client: httpx.AsyncClient, material_id: int) -> httpx.Response:
    return await client.post(f"/api/materials/{material_id}/continue")


async def test_a_continue_reads_on_with_a_blank_page_in_place_of_each_unreadable_page(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    pdf = make_pdf(PAUSED)
    material_id = await give_pdf(client, PAUSED)

    response = await continue_material(client, material_id)

    assert response.status_code == 202
    shown = (await client.get(f"/api/materials/{material_id}")).json()
    assert shown["state"] == "ready"
    assert shown["unreadable_pages"] == [{"number": 2, "reason": "picture"}]
    [(_, sent, _)] = ai.uploads
    sent_pages = PdfReader(io.BytesIO(sent)).pages
    assert [page.extract_text() for page in sent_pages] == [
        "Cells make energy from food.",
        "",
        "Cells need oxygen.",
    ]
    assert [page.mediabox for page in sent_pages] == [
        page.mediabox for page in PdfReader(io.BytesIO(pdf)).pages
    ]
    assert b"PICTURE" not in everything_in(sent)
    async with empty_database.transaction() as db:
        copy_path = (await db.get_one(Material, material_id)).copy_path
    assert copy_path is not None
    assert await asyncio.to_thread(Path(copy_path).read_bytes) == pdf


async def test_a_blanked_page_leaves_nothing_of_itself_in_the_upload_when_pages_share_resources(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    # Both pages have the same resources: each image is in the resources of both pages.
    pdf = pdf_from(
        [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [7 0 R 9 0 R] /Count 2 >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            image(b"GOODIMAGE"),
            image(b"BAD_IMAGE"),
            b"<< /Font << /F1 3 0 R >> /XObject << /Im1 4 0 R /Im2 5 0 R >> >>",
            page(contents=8),
            pdf_stream(text_page("A long caption under the photo of a cell.") + b" /Im1 Do"),
            page(contents=10),
            pdf_stream(text_page("Fig SECRET") + b" /Im2 Do"),
        ]
    )
    started = await client.post(
        "/api/materials/pdf", files={"file": ("a.pdf", pdf, "application/pdf")}
    )

    await continue_material(client, started.json()["id"])

    sent = everything_in(ai.uploads[0][1])
    assert b"GOODIMAGE" in sent
    assert b"BAD_IMAGE" not in sent
    assert b"SECRET" not in sent


def page(*, contents: int) -> bytes:
    return b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Resources 6 0 R " + (
        b"/Contents %d 0 R >>" % contents
    )


def image(data: bytes) -> bytes:
    entries = b"/Type /XObject /Subtype /Image /Width %d /Height 1 /ColorSpace /DeviceGray "
    return pdf_stream(data, entries % len(data) + b"/BitsPerComponent 8")


async def test_two_continues_at_once_make_one_split(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi()
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await give_pdf(client, PAUSED)
        first = asyncio.create_task(continue_material(client, material_id))
        second = asyncio.create_task(continue_material(client, material_id))
        async with asyncio.timeout(5):
            done, _ = await asyncio.wait([first, second], return_when=asyncio.FIRST_COMPLETED)
        refused = done.pop().result()
        held.release.set()
        replies = await asyncio.gather(first, second)

    assert sorted(reply.status_code for reply in replies) == [202, 409]
    assert refused.status_code == 409
    assert held.jobs().count("split") == 1
    assert len(held.uploads) == 1


@pytest.mark.parametrize("state", ["reading", "ready"])
async def test_a_continue_of_a_material_that_waits_for_no_decision_is_refused(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, state: str
) -> None:
    material_id = await give_pdf(client, PAUSED)
    async with empty_database.transaction() as db:
        (await db.get_one(Material, material_id)).status = state

    response = await continue_material(client, material_id)

    assert response.status_code == 409
    assert ai.requests == []


async def test_a_continue_of_an_unknown_material_is_refused(client: httpx.AsyncClient) -> None:
    response = await continue_material(client, 999_999)

    assert response.status_code == 404


async def test_a_continue_over_the_budget_is_refused_and_the_material_still_waits(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await give_pdf(client, PAUSED)
    await spend(empty_database, "20", clock.now())

    response = await continue_material(client, material_id)

    assert response.status_code == 429
    assert (await client.get(f"/api/materials/{material_id}")).json()["state"] == (
        "unreadable_pages"
    )
    assert (ai.uploads, ai.requests) == ([], [])


async def test_a_continue_while_another_step_runs_is_refused(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi()
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await give_pdf(client, PAUSED)
        other = asyncio.create_task(client.post("/api/materials/text", json={"text": "Cells."}))
        async with asyncio.timeout(5):
            await held.asked.wait()
        response = await continue_material(client, material_id)
        held.release.set()
        await other

    assert response.status_code == 409
    assert "still working on your other material" in response.json()["detail"]


async def test_a_continue_long_after_the_material_was_given_is_reading_until_its_own_step_expires(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi()
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await give_pdf(client, PAUSED)
        clock.time = datetime(2026, 2, 1, tzinfo=UTC)
        continued = asyncio.create_task(continue_material(client, material_id))
        async with asyncio.timeout(5):
            await held.asked.wait()
        reading = (await client.get(f"/api/materials/{material_id}")).json()["state"]
        clock.time += STEP_EXPIRY - timedelta(seconds=1)
        still_reading = (await client.get(f"/api/materials/{material_id}")).json()["state"]
        clock.time += timedelta(seconds=1)
        expired = (await client.get(f"/api/materials/{material_id}")).json()["state"]
        held.release.set()
        await continued

    assert (reading, still_reading, expired) == ("reading", "reading", "failed")


async def test_suros_own_copy_is_read_for_a_continue(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    ai = ScriptedAi()
    async with open_client(empty_database, OutsideServices(ai, clock, storage)) as client:
        material_id = await give_pdf(client, PAUSED)
    async with empty_database.transaction() as db:
        material = (await db.scalars(select(Material))).one()
    assert material.copy_path is not None
    await asyncio.to_thread(Path(material.copy_path).unlink)

    async with open_client(empty_database, OutsideServices(ai, clock, storage)) as client:
        await continue_material(client, material_id)
        shown = (await client.get(f"/api/materials/{material_id}")).json()

    assert shown["state"] == "failed"
    assert ai.uploads == []


async def test_a_link_to_a_blanked_page_does_not_bring_the_page_into_the_upload(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    pdf = pdf_from(
        [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [5 0 R 8 0 R] /Count 2 >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            image(b"BAD_IMAGE"),
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Contents 6 0 R "
            + b"/Resources << /Font << /F1 3 0 R >> >> /Annots [7 0 R] >>",
            pdf_stream(text_page("Contents: the photo of a cell is on the next page.")),
            b"<< /Type /Annot /Subtype /Link /Rect [0 0 100 20] /Dest [8 0 R /Fit] >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Contents 9 0 R "
            + b"/Resources << /Font << /F1 3 0 R >> /XObject << /Im2 4 0 R >> >> >>",
            pdf_stream(text_page("Fig SECRET") + b" /Im2 Do"),
        ]
    )
    started = await client.post(
        "/api/materials/pdf", files={"file": ("a.pdf", pdf, "application/pdf")}
    )

    await continue_material(client, started.json()["id"])

    sent = everything_in(ai.uploads[0][1])
    assert b"next page" in sent
    assert b"BAD_IMAGE" not in sent
    assert b"SECRET" not in sent
