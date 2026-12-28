"""A PDF with a damaged page that pypdf repairs or leaves out, and that PDFium cannot load."""

import io

import httpx
import pytest
from pypdf import PdfReader

from suro.database import Database
from suro.outside import OcrPage
from tests.material.test_form_fields import in_quiz_on
from tests.material.test_scan_pages import FULL_PICTURE, HIDDEN_TEXT
from tests.material.test_scans import SCAN
from tests.ocr_support import ScriptedOcr
from tests.pdf_support import PICTURE, make_pdf
from tests.quiz_support import PAGES, answer, judge_requests, saved_answers, settled
from tests.support import ScriptedAi, give_pdf, saved_pages

SCANNED = FULL_PICTURE + HIDDEN_TEXT


@pytest.fixture
def ocr() -> ScriptedOcr:
    return ScriptedOcr()


def pdf_with_a_damaged_page(pages: list[str | bytes], number: int) -> bytes:
    """The PDF of these pages, where the object of one page has a damaged header."""
    pdf = make_pdf(pages)
    kids = PdfReader(io.BytesIO(pdf)).pages[number - 1].indirect_reference
    assert kids is not None
    header = b"\n%d 0 obj\n" % kids.idnum
    assert pdf.count(header) == 1
    return pdf.replace(header, header.replace(b"obj", b"xbj"))


def pdf_with_a_lost_page(pages: list[str | bytes], number: int) -> bytes:
    """The PDF of these pages, where one page is not a page. pypdf counts one page fewer."""
    pdf = make_pdf(pages)
    page = PdfReader(io.BytesIO(pdf)).pages[number - 1].indirect_reference
    assert page is not None
    start = pdf.index(b"\n%d 0 obj\n" % page.idnum)
    end = pdf.index(b"endobj", start)
    lost = pdf[start:end].replace(b"/Type /Page", b"/Type /Pagx")
    assert lost != pdf[start:end]
    return pdf[:start] + lost + pdf[end:]


async def test_one_damaged_page_does_not_stop_the_search_for_scans_on_the_others(
    client: httpx.AsyncClient, empty_database: Database, ocr: ScriptedOcr
) -> None:
    ocr.replies = [OcrPage(SCAN, 0.99)] * 3

    await give_pdf(client, pdf_with_a_damaged_page([SCANNED] * 3, 3))

    assert [page.text for page in await saved_pages(empty_database)] == [SCAN] * 3


async def test_the_ocr_text_goes_to_the_right_page_after_a_lost_page(
    client: httpx.AsyncClient, empty_database: Database, ocr: ScriptedOcr
) -> None:
    ocr.replies = [OcrPage(SCAN, 0.99)]

    await give_pdf(client, pdf_with_a_lost_page([PAGES[0], PAGES[1], PAGES[2], SCANNED], 2))

    pages = await saved_pages(empty_database)
    assert [page.read_from for page in pages] == ["text", "text", "ocr"]
    assert pages[2].text == SCAN


async def test_an_answer_on_a_damaged_page_gets_a_verdict(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    pdf = pdf_with_a_damaged_page([PAGES[0], PICTURE, *PAGES[2:]], 2)
    material_id = await in_quiz_on(client, ai, pdf)

    await answer(client, material_id, "Cells make energy.")
    await settled(client, material_id)

    [saved] = await saved_answers(empty_database)
    assert (saved.failure, saved.verdict, len(judge_requests(ai))) == (None, "move_on", 1)


async def test_a_pdf_that_states_too_few_pages_has_its_last_scan_read(
    client: httpx.AsyncClient, empty_database: Database, ocr: ScriptedOcr
) -> None:
    ocr.replies = [OcrPage(SCAN, 0.99)]
    pdf = make_pdf([*PAGES[:3], SCANNED])
    assert pdf.count(b"/Count 4") == 1

    await give_pdf(client, pdf.replace(b"/Count 4", b"/Count 2"))

    pages = await saved_pages(empty_database)
    assert [page.read_from for page in pages] == ["text", "text", "text", "ocr"]
    assert pages[3].text == SCAN
