"""The OCR and the judge see the filled fields of a form."""

import base64
import io
from typing import Any, cast

import httpx
import pytest
from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.generic import (
    ArrayObject,
    DictionaryObject,
    FloatObject,
    NameObject,
    NumberObject,
    StreamObject,
    TextStringObject,
)

from tests.material.test_scan_pages import written
from tests.material.test_scans import shown
from tests.ocr_support import ScriptedOcr
from tests.pdf_support import make_pdf
from tests.quiz_support import (
    PAGES,
    QUIZ_SPLIT,
    answer,
    judge_requests,
    judged,
    settled,
)
from tests.support import ScriptedAi, ai_reply, give_pdf
from tests.teaching_support import OFFER, rated, said, send

FILLED = "Osmosis moves water"


@pytest.fixture
def ocr() -> ScriptedOcr:
    return ScriptedOcr()


def pdf_with_a_filled_field(pages: list[str | bytes], number: int) -> bytes:
    """The PDF of these pages, where one page also has a filled text field with its own look."""
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(make_pdf(pages))))
    page = writer.pages[number - 1]
    box = ArrayObject([FloatObject(n) for n in (10, 80, 190, 120)])
    look = StreamObject()
    look.set_data(b"/Tx BMC BT /F1 16 Tf 0 g 4 12 Td (%s) Tj ET EMC" % FILLED.encode())
    fonts = cast("Any", page["/Resources"])["/Font"]
    look.update(
        {
            NameObject("/Type"): NameObject("/XObject"),
            NameObject("/Subtype"): NameObject("/Form"),
            NameObject("/BBox"): ArrayObject([FloatObject(n) for n in (0, 0, 180, 40)]),
            NameObject("/Resources"): DictionaryObject({NameObject("/Font"): fonts}),
        }
    )
    field = writer._add_object(
        DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Annot"),
                NameObject("/Subtype"): NameObject("/Widget"),
                NameObject("/FT"): NameObject("/Tx"),
                NameObject("/T"): TextStringObject("answer"),
                NameObject("/V"): TextStringObject(FILLED),
                NameObject("/DA"): TextStringObject("/F1 16 Tf 0 g"),
                NameObject("/F"): NumberObject(4),
                NameObject("/Rect"): box,
                NameObject("/AP"): DictionaryObject({NameObject("/N"): writer._add_object(look)}),
            }
        )
    )
    page[NameObject("/Annots")] = ArrayObject([field])
    writer.root_object[NameObject("/AcroForm")] = DictionaryObject(
        {
            NameObject("/Fields"): ArrayObject([field]),
            NameObject("/DR"): DictionaryObject({NameObject("/Font"): fonts}),
        }
    )
    return written(writer)


def shows_something(image: bytes) -> bool:
    gray = Image.open(io.BytesIO(image)).convert("L")
    return any(gray.histogram()[:128])


async def in_quiz_on(client: httpx.AsyncClient, ai: ScriptedAi, pdf: bytes) -> int:
    """A quiz on a PDF whose first concept is on page 2. The learner uses pictures as they are."""
    ai.replies = [ai_reply(QUIZ_SPLIT)]
    ai.scripts |= {
        "judge": [judged()],
        "tutor": [said()],
        "tutor_rating": rated("strong"),
        "tutor_move": [said()],
    }
    material_id = await give_pdf(client, pdf)
    if (await shown(client, material_id))["state"] == "unreadable_pages":
        used = await client.post(
            f"/api/materials/{material_id}/continue", json={"use_as_pictures": True}
        )
        assert used.status_code == 202
    assert (await shown(client, material_id))["state"] == "ready"
    started = await client.post(f"/api/materials/{material_id}/teaching/start")
    assert started.status_code == 200
    await send(client, material_id, "Strong.")
    await send(client, material_id, "Strong.")
    accepted = await client.post(OFFER.format(material_id), json={"accept": True})
    assert accepted.json()["state"] == "quiz"
    return material_id


async def test_the_ocr_sees_a_filled_form_field(
    client: httpx.AsyncClient, ocr: ScriptedOcr
) -> None:
    await give_pdf(client, pdf_with_a_filled_field([PAGES[0], b""], 2))

    [image] = ocr.images
    assert shows_something(image)


async def test_the_judge_sees_a_filled_form_field(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    pdf = pdf_with_a_filled_field([PAGES[0], b"", *PAGES[2:]], 2)
    material_id = await in_quiz_on(client, ai, pdf)

    await answer(client, material_id, "Cells make energy.")
    await settled(client, material_id)

    [request] = judge_requests(ai)
    [image] = [b for b in request.messages[0]["content"] if b["type"] == "image"]
    assert shows_something(base64.b64decode(image["source"]["data"]))
