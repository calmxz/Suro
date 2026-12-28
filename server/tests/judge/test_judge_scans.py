"""The judge reads a page with no text of its own as an image."""

import base64
import io

import httpx
from PIL import Image
from sqlalchemy import update

from suro.database import Database
from suro.models import Page
from tests.quiz_support import answer, in_quiz, judge_message, judge_requests, settled
from tests.support import ScriptedAi


async def judged_with(client: httpx.AsyncClient, ai: ScriptedAi, material_id: int) -> list[dict]:
    await answer(client, material_id, "Cells make energy.")
    await settled(client, material_id)
    [request] = judge_requests(ai)
    return request.messages[0]["content"]


async def test_the_judge_gets_a_scanned_page_as_an_image(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await in_quiz(client, ai)
    async with empty_database.transaction() as db:
        await db.execute(
            update(Page).where(Page.number == 2).values(text="0CR w0rds", read_from="ocr")
        )

    label, image, text, _ = await judged_with(client, ai, material_id)

    assert label == {"type": "text", "text": "Page 2 of the passage is this image:"}
    assert image["source"]["media_type"] == "image/jpeg"
    data = base64.b64decode(image["source"]["data"])
    assert Image.open(io.BytesIO(data)).format == "JPEG"
    assert "[page 2]\nThis page is the image above." in text["text"]
    # The judge reads the page, and never the errors of the OCR.
    assert "0CR" not in text["text"]


async def test_a_concept_on_text_pages_gets_no_image(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_quiz(client, ai)

    blocks = await judged_with(client, ai, material_id)

    assert [block["type"] for block in blocks] == ["text", "text"]


async def test_a_word_that_the_ocr_read_on_a_scan_is_a_word_of_the_concept(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await in_quiz(client, ai)
    async with empty_database.transaction() as db:
        await db.execute(
            update(Page).where(Page.number == 2).values(text="A gap in the wall.", read_from="ocr")
        )

    await judged_with(client, ai, material_id)

    [request] = judge_requests(ai)
    assert 'these words: "gap"' in judge_message(request)
