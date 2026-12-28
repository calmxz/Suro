"""Which pages of a PDF count as scans, and what Suro does at the edges of the OCR."""

import io
from collections.abc import AsyncIterator
from datetime import timedelta
from types import SimpleNamespace
from typing import Any, cast

import httpx
import pytest
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DictionaryObject, NameObject
from sqlalchemy import update

from suro.database import Database
from suro.material import page_ocr
from suro.material.text_layer import PageText
from suro.models import Material, Page
from suro.outside import OcrPage, OutsideServices
from suro.outside.storage import LocalStorage
from tests.material.test_scans import HIDDEN, SCAN, ScriptedOcr, shown
from tests.support import (
    PICTURE,
    FixedClock,
    ScriptedAi,
    give_pdf,
    make_pdf,
    open_client,
    saved_pages,
    text_page,
)

FULL_PICTURE = b"q 200 0 0 200 0 0 cm /Im1 Do Q "
HIDDEN_TEXT = b" BT 3 Tr /F1 12 Tf 20 100 Td (0sm0sis m0ves vvater thr0ugh) Tj ET"


@pytest.fixture
def ocr() -> ScriptedOcr:
    return ScriptedOcr()


@pytest.fixture
async def client(
    empty_database: Database,
    ai: ScriptedAi,
    clock: FixedClock,
    storage: LocalStorage,
    ocr: ScriptedOcr,
) -> AsyncIterator[httpx.AsyncClient]:
    outside = OutsideServices(ai=ai, clock=clock, storage=storage, ocr=ocr)
    async with open_client(empty_database, outside) as client:
        yield client


def written(writer: PdfWriter) -> bytes:
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def pdf_with_form(contents: bytes, form_contents: bytes) -> bytes:
    """A PDF of one page with these contents, whose form /Fm1 has these other ones."""
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(make_pdf([contents]))))
    resources = cast("Any", writer.pages[0]["/Resources"])
    form = resources["/XObject"]["/Fm1"]
    form.set_data(form_contents)
    form[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): resources["/Font"]})
    return written(writer)


def pdf_with_no_break_space() -> bytes:
    """A picture page, and a page that writes only a no-break space."""
    pages: list[str | bytes] = [PICTURE, b"BT /F3 12 Tf 20 100 Td (A) Tj ET"]
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(make_pdf(pages))))
    font = cast("Any", writer.pages[1]["/Resources"])["/Font"]["/F3"]
    font["/ToUnicode"].set_data(
        b"1 begincodespacerange <00> <FF> endcodespacerange 1 beginbfchar <41> <00A0> endbfchar"
    )
    return written(writer)


@pytest.mark.parametrize("place", ["page", "form"])
async def test_hidden_scanner_text_goes_to_the_ocr_wherever_it_sits(
    client: httpx.AsyncClient, empty_database: Database, ocr: ScriptedOcr, place: str
) -> None:
    ocr.replies = [OcrPage(SCAN, 0.99)]
    pdf = (
        pdf_with_form(FULL_PICTURE + b"/Fm1 Do", HIDDEN_TEXT)
        if place == "form"
        else pdf_with_form(FULL_PICTURE + HIDDEN_TEXT, b"")
    )
    assert "0sm0sis" in PdfReader(io.BytesIO(pdf)).pages[0].extract_text()

    await give_pdf(client, pdf)

    assert [p.text for p in await saved_pages(empty_database)] == [SCAN]
    assert len(ocr.images) == 1


@pytest.mark.parametrize(
    "stamp", ["Scanned with CamScanner", "Downloaded from example.org on 1 May"]
)
async def test_a_full_page_picture_with_only_a_stamp_goes_to_the_ocr(
    client: httpx.AsyncClient, empty_database: Database, ocr: ScriptedOcr, stamp: str
) -> None:
    ocr.replies = [OcrPage(SCAN, 0.99)]

    await give_pdf(client, [FULL_PICTURE + text_page(stamp)])

    [page] = await saved_pages(empty_database)
    assert page.text.strip() != stamp
    assert len(ocr.images) == 1


async def test_a_short_visible_text_does_not_make_the_hidden_text_trusted(
    client: httpx.AsyncClient, empty_database: Database, ocr: ScriptedOcr
) -> None:
    ocr.replies = [OcrPage(SCAN, 0.99)]
    visible = b" BT 0 Tr /F1 12 Tf 20 20 Td (p. 12) Tj ET"

    await give_pdf(client, [FULL_PICTURE + HIDDEN_TEXT + visible])

    [page] = await saved_pages(empty_database)
    assert "0sm0sis" not in page.text
    assert len(ocr.images) == 1


async def test_a_scan_that_was_unreadable_before_the_ocr_is_read_when_given_again(
    client: httpx.AsyncClient, empty_database: Database, ocr: ScriptedOcr
) -> None:
    pdf = make_pdf([PICTURE])
    material_id = await give_pdf(client, pdf)
    # The rows, as the version before the OCR saved them.
    async with empty_database.transaction() as db:
        await db.execute(update(Material).values(status="unreadable"))
        await db.execute(update(Page).values(unreadable_reason="picture", read_from="text"))
    ocr.images.clear()
    ocr.replies = [OcrPage(SCAN, 0.99)]

    assert await give_pdf(client, pdf) == material_id

    assert (await shown(client, material_id))["state"] == "ready"
    assert len(ocr.images) == 1


async def test_a_page_with_hidden_text_that_code_cannot_draw_is_shown_as_unchecked(
    client: httpx.AsyncClient,
    empty_database: Database,
    ocr: ScriptedOcr,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def broken(*_: object) -> list[bytes]:
        raise ValueError("No drawing.")

    monkeypatch.setattr(page_ocr, "page_images", broken)

    material_id = await give_pdf(client, [HIDDEN])

    assert ocr.images == []
    material = await shown(client, material_id)
    assert (material["state"], material["unreadable_pages"]) == ("ready", [])
    [page] = await saved_pages(empty_database)
    assert (material["unchecked_pages"], page.read_from) == ([1], "picture")


async def test_the_reading_check_does_not_name_a_left_out_page_as_a_scan(
    client: httpx.AsyncClient, ai: ScriptedAi, ocr: ScriptedOcr
) -> None:
    ocr.replies = [OcrPage("Fig. 1", 0.99)]
    material_id = await give_pdf(client, ["Cells make energy from food.", PICTURE])

    response = await client.post(f"/api/materials/{material_id}/continue")

    assert response.status_code == 202
    [(_, sent, _)] = ai.uploads
    # The model gets a blank page.
    contents = PdfReader(io.BytesIO(sent)).pages[1].get_contents()
    assert contents is None or contents.get_data().strip() == b""
    [check] = [r for r in ai.requests if r.job == "reading_check"]
    assert "Some pages are scans" not in check.messages[0]["content"][1]["text"]


async def test_after_the_time_limit_the_other_pages_do_not_wait_for_the_ocr(
    client: httpx.AsyncClient, ocr: ScriptedOcr, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = 0.0

    async def slow(image: bytes) -> OcrPage:
        nonlocal now
        ocr.images.append(image)
        now += timedelta(minutes=11).total_seconds()
        return OcrPage(SCAN, 0.99)

    # Only the clock of page_ocr, and not the one of the whole process.
    monkeypatch.setattr(page_ocr, "time", SimpleNamespace(perf_counter=lambda: now))
    monkeypatch.setattr(ocr, "read", slow)

    material_id = await give_pdf(client, [PICTURE] * 5)

    # 22 minutes are below the limit of 30, and 33 minutes are above it.
    assert len(ocr.images) == 3
    material = await shown(client, material_id)
    assert (material["state"], material["unchecked_pages"]) == ("ready", [4, 5])


async def test_a_page_of_only_a_no_break_space_is_nothing_to_teach(
    client: httpx.AsyncClient, empty_database: Database
) -> None:
    material_id = await give_pdf(client, pdf_with_no_break_space())
    pages = await saved_pages(empty_database)
    assert pages[1].text.strip("\n") == "\u00a0"
    assert not any(PageText(p.text, p.unreadable_reason, p.read_from).readable for p in pages)

    material = await shown(client, material_id)
    left_out = await client.post(f"/api/materials/{material_id}/continue")

    assert material["state"] == "unreadable_pages"
    assert (material["has_readable_pages"], left_out.status_code) == (False, 409)
