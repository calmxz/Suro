"""What the tests of the questions on a reading share."""

from typing import Any

import httpx
from sqlalchemy import select

from suro.database import Database
from suro.judge.judging import passage_of
from suro.models import Concept, Material
from suro.outside import AiRequest, OcrPage
from tests.ocr_support import ScriptedOcr
from tests.pdf_support import PICTURE
from tests.support import (
    ScriptedAi,
    ai_reply,
    concept,
    give_pdf,
    objective,
    reading_json,
    reading_page,
    split_json,
)
from tests.teaching_support import said, start_ended, tutor_requests

# Where the OCR found each of two lines: left, top, right, and bottom, as parts of the image.
BOXES = ((0.1, 0.1, 0.9, 0.15), (0.1, 0.8, 0.9, 0.85))
TEXT = "No item of the model is here at all.\nIt killed many people."


def reads(ai: ScriptedAi, *pages: dict[str, Any]) -> None:
    """Both readings give these pages, and the split has one concept, on page 1."""
    reply = ai_reply(reading_json(*pages))
    ai.scripts["reading_check"] = [reply]
    ai.scripts["reading_check_again"] = [reply]
    ai.replies = [ai_reply(split_json([objective("O1", [concept("C1", pages=[1])])]))]
    ai.scripts["tutor"] = ai.scripts["tutor_move"] = [said()]


async def shown(client: httpx.AsyncClient, material_id: int) -> dict[str, Any]:
    return (await client.get(f"/api/materials/{material_id}")).json()


async def answer(client: httpx.AsyncClient, material_id: int, **body: Any) -> httpx.Response:
    """Answers the only question on a reading of the material."""
    [question] = (await shown(client, material_id))["readings"]
    url = f"/api/materials/{material_id}/readings/{question['id']}"
    return await client.post(url, json=body)


async def index_line(client: httpx.AsyncClient, ai: ScriptedAi, material_id: int) -> str:
    """Starts the teaching. The line of page 1 in the index that the tutor gets."""
    await start_ended(client, material_id)
    return line_sent(tutor_requests(ai)[0])


def line_sent(request: AiRequest) -> str:
    """The line of page 1 in the index of a request to the tutor."""
    texts = [part.get("text", "") for part in request.messages[0]["content"]]
    return next(line for line in "\n".join(texts).splitlines() if line.startswith("Page 1:"))


async def text_layer(database: Database) -> str:
    """The text of the OCR that code compares with a concept."""
    async with database.transaction() as db:
        material_id = (await db.scalars(select(Material.id))).one()
        found = Concept(name="C1", pages=[1], quote="")
        return (await passage_of(db, material_id, found)).ocr_text


async def give(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    ocr: ScriptedOcr,
    line: str,
    text: str = TEXT,
    **items: list[str],
) -> int:
    lines = text.count("\n") + 1
    ocr.replies = [
        OcrPage(text, 0.99, tuple((0.1, i / lines, 0.9, (i + 1) / lines) for i in range(lines)))
    ]
    reads(ai, reading_page(1, line, **items))
    return await give_pdf(client, [PICTURE])
