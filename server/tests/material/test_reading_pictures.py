"""The part of the page that a question on a reading shows, and the limit of an answer."""

import io
from typing import Any

import httpx
import pytest
from PIL import Image

from suro.outside import OcrPage
from tests.ocr_support import ScriptedOcr
from tests.pdf_support import PICTURE
from tests.reading_support import BOXES, give, reads, shown
from tests.support import ScriptedAi, give_pdf, reading_page


@pytest.fixture
def ocr() -> ScriptedOcr:
    return ScriptedOcr()


async def part_height(client: httpx.AsyncClient, ocr: ScriptedOcr, material_id: int) -> float:
    """The height of the picture, as a part of the whole page."""
    question = (await shown(client, material_id))["readings"][0]
    url = f"/api/materials/{material_id}/readings/{question['id']}/picture"
    reply = await client.get(url)
    assert (reply.status_code, reply.headers["content-type"]) == (200, "image/jpeg")
    page = Image.open(io.BytesIO(ocr.images[0]))
    return Image.open(io.BytesIO(reply.content)).height / page.height


@pytest.mark.parametrize(
    ("near", "items"),
    [
        ("Theplaguecamein1347toEurope.", {"dates": ["1341"]}),
        ("Jose Rlzal wrote it.", {"names": ["Jose Rizal"]}),
    ],
    ids=["no spaces", "name"],
)
async def test_the_picture_is_a_part_when_the_ocr_has_a_similar_line(
    client: httpx.AsyncClient, ai: ScriptedAi, ocr: ScriptedOcr, near: str, items: dict[str, Any]
) -> None:
    filler = [f"Nothing of it is on this row {c}{c}." for c in "abcdefghijkl"]
    text = "\n".join([*filler, near, *filler])
    material_id = await give(client, ai, ocr, "It says something.", text, **items)

    assert await part_height(client, ocr, material_id) < 0.5


async def test_the_picture_is_around_the_number_and_not_around_a_longer_one(
    client: httpx.AsyncClient, ai: ScriptedAi, ocr: ScriptedOcr
) -> None:
    """A graph with the points (1800,120) and (2600,80). The code check finds no "80" there."""
    # The right line is high, and the other one is low.
    boxes = ((0.1, 0.1, 0.5, 0.11), (0.1, 0.2, 0.5, 0.21), (0.1, 0.5, 0.5, 0.7))
    ocr.replies = [OcrPage("Points of the graph\nB (1800,120)\nF (2600,80)", 0.99, boxes)]
    reads(ai, reading_page(1, "It shows points.", numbers=["80"]))
    material_id = await give_pdf(client, [PICTURE])

    assert 0.2 < await part_height(client, ocr, material_id) < 0.9


async def test_an_item_that_no_line_is_like_shows_the_whole_page(
    client: httpx.AsyncClient, ai: ScriptedAi, ocr: ScriptedOcr
) -> None:
    """The OCR missed the line with the name, so a part around another line misleads."""
    text = "The plague came to Europe in 1347.\nIt killed many people."
    ocr.replies = [OcrPage(text, 0.99, BOXES)]
    reads(ai, reading_page(1, "It came to Milan.", names=["Milan"]))
    material_id = await give_pdf(client, [PICTURE])

    assert await part_height(client, ocr, material_id) == 1


async def test_the_learner_can_see_the_whole_page_too(
    client: httpx.AsyncClient, ai: ScriptedAi, ocr: ScriptedOcr
) -> None:
    """The part can be around the wrong line, because code only looks for a similar one."""
    text = "The plague came to Europe in 1347.\nIt killed many people."
    material_id = await give(client, ai, ocr, "It came in 1341.", text, dates=["1341"])
    [question] = (await shown(client, material_id))["readings"]
    url = f"/api/materials/{material_id}/readings/{question['id']}/picture"

    part = Image.open(io.BytesIO((await client.get(url)).content))
    whole = Image.open(io.BytesIO((await client.get(url, params={"whole": "true"})).content))

    page = Image.open(io.BytesIO(ocr.images[0]))
    assert whole.size == page.size
    assert part.height < whole.height


async def test_an_answer_with_a_huge_body_is_refused(
    client: httpx.AsyncClient, ai: ScriptedAi, ocr: ScriptedOcr
) -> None:
    material_id = await give(client, ai, ocr, "It came in 1341.", dates=["1341"])
    [question] = (await shown(client, material_id))["readings"]

    url = f"/api/materials/{material_id}/readings/{question['id']}"
    reply = await client.post(url, json={"answer": "confirmed", "more": "x" * 1_000_000})

    assert reply.status_code in (400, 413)


async def test_without_positions_the_picture_is_the_whole_page(
    client: httpx.AsyncClient, ai: ScriptedAi, ocr: ScriptedOcr
) -> None:
    # An older version of the OCR service sends none.
    ocr.replies = [OcrPage("The plague came to Europe in 1347.", 0.99)]
    reads(ai, reading_page(1, "It came in 1341.", dates=["1341"]))
    material_id = await give_pdf(client, [PICTURE])

    assert await part_height(client, ocr, material_id) == 1


async def test_the_picture_for_a_number_is_not_around_a_decimal_number(
    client: httpx.AsyncClient, ai: ScriptedAi, ocr: ScriptedOcr
) -> None:
    rows = [f"Sedimentary rock forms in layers {c}{c}." for c in "abcdefghijkl"]
    text = "\n".join([*rows, "Table 3.1 Kinds of rocks", *rows])
    material_id = await give(client, ai, ocr, "Chapter 3 is on rocks.", text, numbers=["3"])

    assert await part_height(client, ocr, material_id) == 1
