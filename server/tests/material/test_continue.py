import asyncio
import io
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast

import httpx
import pytest
from pypdf import PageObject, PdfReader
from pypdf.generic import DictionaryObject, StreamObject
from sqlalchemy import select

from suro.database import Database
from suro.material.material_view import STEP_EXPIRY
from suro.models import BuildsOn, Concept, Material, Objective, QuizQuestion
from suro.outside import OutsideServices
from suro.outside.storage import LocalStorage
from tests.pdf_support import PICTURE, make_pdf, pdf_from, pdf_stream, text_page
from tests.support import (
    FixedClock,
    HeldAi,
    ScriptedAi,
    ai_reply,
    concept,
    give_pdf,
    objective,
    open_client,
    spend,
    split_json,
)

PAUSED = ["Cells make energy from food.", PICTURE, "Cells need oxygen."]


async def continue_material(client: httpx.AsyncClient, material_id: int) -> httpx.Response:
    return await client.post(f"/api/materials/{material_id}/continue")


async def test_a_continue_reads_on_with_a_blank_page_in_place_of_each_unreadable_page(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    pdf = make_pdf(PAUSED)
    material_id = await give_pdf(client, pdf)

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
    assert shown_images(sent_pages[1]) == []
    async with empty_database.transaction() as db:
        copy_path = (await db.get_one(Material, material_id)).copy_path
    assert copy_path is not None
    assert await asyncio.to_thread(Path(copy_path).read_bytes) == pdf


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


def page(contents: int, resources: bytes, extra: bytes = b"") -> bytes:
    return b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Contents %d 0 R " % (
        contents
    ) + b"/Resources %s %s >>" % (resources, extra)


def image(data: bytes) -> bytes:
    entries = b"/Type /XObject /Subtype /Image /Width %d /Height 1 /ColorSpace /DeviceGray "
    return pdf_stream(data, entries % len(data) + b"/BitsPerComponent 8")


def two_page_pdf(first: bytes, objects: list[bytes], *, catalog: bytes = b"") -> bytes:
    """A PDF whose page 1 is `first`, and whose page 2 shows only a picture.

    Object 5 is the font, 6 the picture, and the extra objects start at 7.
    """
    return pdf_from(
        [
            b"<< /Type /Catalog /Pages 2 0 R %s >>" % catalog,
            b"<< /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 >>",
            first,
            page(len(objects) + 7, b"<< /XObject << /Im9 6 0 R >> >>"),
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            image(b"PICTURE"),
            *objects,
            pdf_stream(PICTURE.replace(b"/Im1", b"/Im9")),
        ]
    )


async def uploaded_after_a_continue(client: httpx.AsyncClient, ai: ScriptedAi, pdf: bytes) -> list:
    material_id = await give_pdf(client, pdf)
    assert (await client.get(f"/api/materials/{material_id}")).json()["state"] == (
        "unreadable_pages"
    )
    await continue_material(client, material_id)
    assert (await client.get(f"/api/materials/{material_id}")).json()["state"] == "ready"
    return list(PdfReader(io.BytesIO(ai.uploads[0][1])).pages)


def shown_images(page: PageObject) -> list[bytes]:
    """The data of each image that the content of a page shows."""
    contents = page.get_contents()
    names = [] if contents is None else [o[0] for o, op in contents.operations if op == b"Do"]
    if not names:
        return []
    xobjects = cast("DictionaryObject", cast("DictionaryObject", page["/Resources"])["/XObject"])
    return [cast("StreamObject", xobjects[name]).get_data() for name in names]


CAPTION = text_page("A long caption under the photo of a cell.")


async def test_a_blanked_page_shows_nothing_and_a_page_that_shares_its_contents_keeps_them(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    # Page 1 and page 2 have one content stream. Page 2 reads it with a font of broken
    # characters, and page 3 shows a picture with the resources of page 1.
    pdf = pdf_from(
        [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R 4 0 R 5 0 R] /Count 3 >>",
            page(6, b"7 0 R"),
            page(6, b"<< /Font << /F1 10 0 R >> /XObject << /Im1 9 0 R >> >>"),
            page(11, b"7 0 R"),
            pdf_stream(CAPTION + b" /Im1 Do"),
            b"<< /Font << /F1 8 0 R >> /XObject << /Im1 9 0 R /Im2 9 0 R >> >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            image(b"PICTURE"),
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /ToUnicode 12 0 R >>",
            pdf_stream(text_page("Fig") + b" /Im2 Do"),
            pdf_stream(
                b"1 begincodespacerange <00> <FF> endcodespacerange "
                b"1 beginbfrange <20> <7E> <E000> endbfrange"
            ),
        ]
    )

    first, second, third = await uploaded_after_a_continue(client, ai, pdf)

    # pypdf ends a line at an image.
    assert first.extract_text().strip() == "A long caption under the photo of a cell."
    assert shown_images(first) == [b"PICTURE"]
    for blanked in (second, third):
        assert (blanked.extract_text(), shown_images(blanked)) == ("", [])
        assert blanked.mediabox == first.mediabox


async def test_a_kept_page_keeps_its_note_and_its_filled_field(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    pdf = two_page_pdf(
        page(9, b"<< /Font << /F1 5 0 R >> >>", b"/Annots [7 0 R 8 0 R]"),
        [
            (
                b"<< /Type /Annot /Subtype /FreeText /Rect [0 0 100 20] /Contents (A note) "
                b"/DA (/Helv 12 Tf 0 g) >>"
            ),
            (
                b"<< /Type /Annot /Subtype /Widget /FT /Tx /T (name) /V (Ada) /Rect [0 30 100 50] "
                b"/P 3 0 R >>"
            ),
            pdf_stream(CAPTION),
        ],
        catalog=b"/AcroForm << /Fields [8 0 R] >>",
    )

    first, second = await uploaded_after_a_continue(client, ai, pdf)

    annotations = [a.get_object() for a in first["/Annots"]]
    assert [(a["/Subtype"], a.get("/Contents")) for a in annotations] == [
        ("/FreeText", "A note"),
        ("/Widget", None),
    ]
    fields = PdfReader(io.BytesIO(ai.uploads[0][1])).get_fields()
    assert fields is not None
    assert fields["name"]["/V"] == "Ada"
    assert "/Annots" not in second


async def test_a_form_with_no_resources_of_its_own_keeps_the_image_of_its_page(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    pdf = two_page_pdf(
        page(8, b"<< /Font << /F1 5 0 R >> /XObject << /Fm1 7 0 R /Im1 6 0 R >> >>"),
        [
            pdf_stream(b"/Im1 Do", b"/Type /XObject /Subtype /Form /BBox [0 0 200 200]"),
            pdf_stream(CAPTION + b" /Fm1 Do"),
        ],
    )

    first, _ = await uploaded_after_a_continue(client, ai, pdf)

    assert sorted(first["/Resources"]["/XObject"]) == ["/Fm1", "/Im1"]


async def test_a_missing_or_null_image_on_a_kept_page_does_not_fail_a_continue(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    pdf = two_page_pdf(
        page(7, b"<< /Font << /F1 5 0 R >> /XObject << /Null null >> >>"),
        [pdf_stream(CAPTION + b" /Gone Do /Null Do")],
    )

    first, _ = await uploaded_after_a_continue(client, ai, pdf)

    # pypdf ends a line at an image.
    assert first.extract_text().strip() == "A long caption under the photo of a cell."


async def test_a_link_to_the_left_out_page_reaches_the_blank_page(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    pdf = two_page_pdf(
        page(8, b"<< /Font << /F1 5 0 R >> >>", b"/Annots [7 0 R]"),
        [
            b"<< /Type /Annot /Subtype /Link /Rect [0 0 100 20] /Dest [4 0 R /Fit] >>",
            pdf_stream(CAPTION),
        ],
    )

    first, second = await uploaded_after_a_continue(client, ai, pdf)

    [link] = [a.get_object() for a in first["/Annots"]]
    assert link["/Dest"][0].idnum == second.indirect_reference.idnum
    assert (second.extract_text(), shown_images(second)) == ("", [])


async def test_a_left_out_page_is_never_saved_with_a_concept_and_the_broken_rules_name_it(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.replies = [
        ai_reply(
            split_json(
                [
                    objective("O1", [concept("C1", pages=[1, 2]), concept("C2", pages=[2])]),
                    objective("O2", [concept("C3", pages=[2]), concept("C4", pages=[2, 9])]),
                    objective(
                        "O3",
                        [concept("C5", pages=[3]), concept("C6", pages=[3])],
                        builds_on=("C1", "C2"),
                    ),
                ]
            )
        )
    ]
    material_id = await give_pdf(client, PAUSED)

    await continue_material(client, material_id)

    shown = (await client.get(f"/api/materials/{material_id}")).json()
    assert [(o["title"], o["concepts"]) for o in shown["objectives"]] == [
        ("Objective O1", [{"name": "Concept C1"}]),
        ("Objective O3", [{"name": "Concept C5"}, {"name": "Concept C6"}]),
    ]
    async with empty_database.transaction() as db:
        material = await db.get_one(Material, material_id)
        concepts = (await db.scalars(select(Concept).order_by(Concept.id))).all()
        questions = (await db.scalars(select(QuizQuestion))).all()
        builds_on = (await db.scalars(select(BuildsOn))).all()
    assert [(c.name, c.pages) for c in concepts] == [
        ("Concept C1", [1]),
        ("Concept C5", [3]),
        ("Concept C6", [3]),
    ]
    assert {q.concept_id for q in questions} == {c.id for c in concepts}
    assert [b.concept_id for b in builds_on] == [concepts[0].id]
    assert material.broken_rules == [
        "C1 names the pages [1, 2], and Suro left out the pages [2].",
        "C2 names the pages [2], and Suro left out the pages [2].",
        "C3 names the pages [2], and Suro left out the pages [2].",
        "C4 names the pages [2, 9], not pages 1 to 3.",
        "C4 names the pages [2, 9], and Suro left out the pages [2].",
    ]


async def test_a_split_with_concepts_only_on_left_out_pages_can_be_tried_again(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.replies = [
        ai_reply(
            split_json([objective("O1", [concept("C1", pages=[2]), concept("C2", pages=[2])])])
        ),
        ai_reply(split_json([objective("O1", [concept("C1"), concept("C2", pages=[1, 2])])])),
    ]
    material_id = await give_pdf(client, PAUSED)

    await continue_material(client, material_id)

    assert (await client.get(f"/api/materials/{material_id}")).json()["state"] == "refused"
    async with empty_database.transaction() as db:
        assert (await db.scalars(select(Objective))).all() == []

    await client.post(f"/api/materials/{material_id}/split-again")

    assert (await client.get(f"/api/materials/{material_id}")).json()["state"] == "ready"
    assert ai.jobs() == ["reading_check", "split", "split"]
    async with empty_database.transaction() as db:
        assert [c.pages for c in await db.scalars(select(Concept).order_by(Concept.id))] == [
            [1],
            [1],
        ]
