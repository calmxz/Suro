"""Scans and photos: OCR reads their text, and Suro goes on without it when it must."""

import io
from typing import Any

import httpx
import pytest
from PIL import Image
from pypdf import PdfReader
from sqlalchemy import select

from suro.database import Database
from suro.material import page_ocr
from suro.material.ocr_models import OcrLine
from suro.outside import OcrPage
from tests.ocr_support import ScriptedOcr
from tests.pdf_support import BROKEN, PICTURE
from tests.support import (
    ScriptedAi,
    ai_reply,
    give_pdf,
    give_text,
    reading_json,
    reading_page,
    saved_pages,
)

SCAN = "Osmosis moves water through a membrane."
# The hidden text of a scanner over its picture.
HIDDEN = PICTURE + b" BT 3 Tr /F1 12 Tf 20 100 Td (0sm0sis m0ves vvater thr0ugh) Tj ET"


@pytest.fixture
def ocr() -> ScriptedOcr:
    return ScriptedOcr()


async def shown(client: httpx.AsyncClient, material_id: int) -> dict:
    return (await client.get(f"/api/materials/{material_id}")).json()


@pytest.mark.parametrize("page", [PICTURE, HIDDEN, BROKEN], ids=["picture", "hidden", "broken"])
async def test_ocr_fills_the_text_of_a_page_that_code_cannot_read_well(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    ocr: ScriptedOcr,
    page: bytes,
) -> None:
    ocr.replies = [OcrPage(SCAN, 0.99)]

    material_id = await give_pdf(client, ["Cells make energy from food.", page])

    material = await shown(client, material_id)
    assert (material["state"], material["unreadable_pages"]) == ("ready", [])
    assert material["unchecked_pages"] == []
    assert [p.text for p in await saved_pages(empty_database)] == [
        "Cells make energy from food.",
        SCAN,
    ]
    [image] = ocr.images
    assert Image.open(io.BytesIO(image)).format == "JPEG"
    # The model gets the real page, and no blank one.
    [(_, sent, _)] = ai.uploads
    assert PdfReader(io.BytesIO(sent)).pages[1].get_contents() is not None


async def test_code_checks_the_reading_of_a_scan_against_the_ocr(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, ocr: ScriptedOcr
) -> None:
    ocr.replies = [OcrPage("The plague came to Europe in 1347.", 0.99)]
    wrong = ai_reply(reading_json(reading_page(1, dates=["1341"])))
    ai.scripts["reading_check"] = [wrong]
    ai.scripts["reading_check_again"] = [wrong]

    await give_pdf(client, [PICTURE])

    assert ai.jobs() == ["reading_check", "reading_check_again", "split"]
    [page] = await saved_pages(empty_database)
    assert page.not_confirmed == ["1341"]


@pytest.mark.parametrize(
    ("text", "items", "is_found"),
    [
        # The OCR misread one word between the number and its unit.
        (
            "It sold 600 metion gallons, and 420 million.",
            {"numbers": ["600 million gallons"]},
            True,
        ),
        # The page writes the two terms as one.
        ("The procedural and declarative memory.", {"terms": ["procedural memory"]}, True),
        # A wrong number is still a question, also when its unit is right.
        ("It sold 600 million gallons.", {"numbers": ["800 million gallons"]}, False),
        ("It sold 1600 million gallons.", {"numbers": ["600 million gallons"]}, False),
        ("Glles de Corbeil wrote of the plague.", {"names": ["Gilles de Corbeil"]}, False),
    ],
    ids=["misread word", "joined terms", "wrong number", "inside a number", "wrong name"],
)
async def test_an_item_of_several_words_is_found_when_the_scan_has_each_word(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    ocr: ScriptedOcr,
    text: str,
    items: dict[str, Any],
    *,
    is_found: bool,
) -> None:
    ocr.replies = [OcrPage(text, 0.99)]
    reading = ai_reply(reading_json(reading_page(1, **items)))
    ai.scripts["reading_check"] = ai.scripts["reading_check_again"] = [reading]

    await give_pdf(client, [PICTURE])

    [page] = await saved_pages(empty_database)
    [item] = next(iter(items.values()))
    assert page.not_confirmed == ([] if is_found else [item])


async def test_a_page_with_real_text_needs_the_words_of_an_item_together(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    reading = ai_reply(reading_json(reading_page(1, terms=["procedural memory"])))
    ai.scripts["reading_check"] = ai.scripts["reading_check_again"] = [reading]

    await give_pdf(client, ["The procedural and declarative memory."])

    [page] = await saved_pages(empty_database)
    assert page.not_confirmed == ["procedural memory"]


@pytest.mark.parametrize(
    "reply",
    [ConnectionError("No OCR."), OcrPage("0sm05is rnoves vvater tbrough", 0.7)],
    ids=["failed", "unsure"],
)
async def test_without_a_sure_ocr_suro_goes_on_alone_and_says_that_the_page_is_not_checked(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    ocr: ScriptedOcr,
    reply: OcrPage | Exception,
) -> None:
    ocr.replies = [reply]
    ai.scripts["reading_check"] = [ai_reply(reading_json(reading_page(1, dates=["1347"])))]

    material_id = await give_pdf(client, [PICTURE])

    material = await shown(client, material_id)
    assert (material["state"], material["unchecked_pages"]) == ("ready", [1])
    # Nothing can confirm the date, so no second reading is paid.
    assert ai.jobs() == ["reading_check", "split"]
    [page] = await saved_pages(empty_database)
    assert (page.text, page.not_confirmed) == ("", [])


async def test_a_page_with_almost_no_text_after_the_ocr_waits_for_the_learner(
    client: httpx.AsyncClient, ai: ScriptedAi, ocr: ScriptedOcr
) -> None:
    ocr.replies = [OcrPage("Fig. 1", 0.99)]

    material_id = await give_pdf(client, [PICTURE])
    waiting = await shown(client, material_id)
    left_out = await client.post(f"/api/materials/{material_id}/continue")
    paid_before = list(ai.requests)
    used = await client.post(
        f"/api/materials/{material_id}/continue", json={"use_as_pictures": True}
    )

    assert waiting["state"] == "unreadable_pages"
    assert waiting["unreadable_pages"] == [{"number": 1, "reason": "picture"}]
    assert waiting["has_readable_pages"] is False
    # Without its only page, nothing is left to teach.
    assert (left_out.status_code, paid_before) == (409, [])
    assert used.status_code == 202
    ready = await shown(client, material_id)
    assert (ready["state"], ready["unreadable_pages"]) == ("ready", [])
    assert ready["unchecked_pages"] == [1]


async def test_after_two_failures_in_a_row_the_other_pages_do_not_wait_for_the_ocr(
    client: httpx.AsyncClient, ocr: ScriptedOcr
) -> None:
    ocr.replies = [ConnectionError(), ConnectionError(), OcrPage(SCAN, 0.99)]

    material_id = await give_pdf(client, [PICTURE] * 4)

    assert len(ocr.images) == 2
    assert (await shown(client, material_id))["unchecked_pages"] == [1, 2, 3, 4]


async def test_more_pages_than_the_limit_of_the_ocr_are_too_long_with_no_call(
    client: httpx.AsyncClient, ai: ScriptedAi, ocr: ScriptedOcr
) -> None:
    material_id = await give_pdf(client, [PICTURE] * (page_ocr.PAGE_LIMIT + 1))

    assert (await shown(client, material_id))["state"] == "too_long"
    assert (ocr.images, ai.requests) == ([], [])


async def test_scans_with_a_text_of_their_own_come_after_the_pages_that_need_the_ocr(
    client: httpx.AsyncClient, empty_database: Database, ocr: ScriptedOcr
) -> None:
    ocr.replies = [OcrPage(SCAN, 0.99)] * page_ocr.PAGE_LIMIT

    await give_pdf(client, [HIDDEN] * page_ocr.PAGE_LIMIT + [PICTURE])

    assert len(ocr.images) == page_ocr.PAGE_LIMIT
    texts = [page.text for page in await saved_pages(empty_database)]
    # The last scan keeps its hidden text, and the picture is read.
    assert [n for n, text in enumerate(texts, 1) if text != SCAN] == [page_ocr.PAGE_LIMIT]


async def test_a_page_with_visible_text_over_a_picture_needs_no_ocr(
    client: httpx.AsyncClient, ocr: ScriptedOcr
) -> None:
    visible = HIDDEN + b" BT 0 Tr /F1 12 Tf 20 50 Td (Cells make energy from food.) Tj ET"

    await give_pdf(client, [visible])

    assert ocr.images == []


async def test_the_ledger_has_the_pages_and_the_seconds_of_the_ocr_apart_from_the_ai_calls(
    client: httpx.AsyncClient, empty_database: Database, ocr: ScriptedOcr
) -> None:
    ocr.replies = [OcrPage(SCAN, 0.99), OcrPage(SCAN, 0.99)]

    material_id = await give_pdf(client, [PICTURE, "Cells make energy from food.", PICTURE])

    async def lines() -> list[tuple[int | None, int]]:
        async with empty_database.transaction() as db:
            lines = (await db.scalars(select(OcrLine))).all()
        assert all(line.seconds > 0 for line in lines)
        return [(line.material_id, line.pages) for line in lines]

    before = await lines()
    await client.delete(f"/api/materials/{material_id}")
    # The spending stays after the session is gone.
    assert (before, await lines()) == ([(material_id, 2)], [(None, 2)])


async def test_a_pasted_text_of_broken_characters_never_goes_to_the_ocr(
    client: httpx.AsyncClient, ocr: ScriptedOcr, caplog: pytest.LogCaptureFixture
) -> None:
    material_id = await give_text(client, "\ue000\ue001 " * 20)

    assert (await shown(client, material_id))["state"] == "unreadable"
    assert ocr.images == []
    assert caplog.records == []
