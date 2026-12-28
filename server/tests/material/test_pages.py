import httpx
import pytest
from pypdf import PageObject

from suro.database import Database
from suro.material import text_layer
from tests.pdf_support import (
    BROKEN,
    DRAWING,
    EMPTY,
    NUL_AND_SURROGATE,
    PICTURE,
    pdf_from,
    pdf_stream,
    text_page,
)
from tests.support import ScriptedAi, give_pdf, give_text, saved_pages


async def test_a_pdf_with_only_pictures_waits_for_the_learner_with_no_upload_and_no_ai_call(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await give_pdf(client, [PICTURE, DRAWING, EMPTY])

    shown = (await client.get(f"/api/materials/{material_id}")).json()
    # A picture can be a diagram that the learner wants to use.
    assert (shown["state"], shown["has_readable_pages"]) == ("unreadable_pages", False)
    assert (ai.uploads, ai.requests) == ([], [])


async def test_each_page_that_suro_cannot_read_is_listed_and_nothing_is_paid_before_the_learner_decides(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    pages = [
        "Cells make energy from food.",
        PICTURE,
        BROKEN,
        EMPTY,
        DRAWING,
        "Part II",
        text_page("A long caption under the photo of a cell.") + b" " + PICTURE,
    ]

    material_id = await give_pdf(client, pages)
    shown = (await client.get(f"/api/materials/{material_id}")).json()
    other = await client.post("/api/materials/text", json={"text": "Cells."})

    assert shown["state"] == "unreadable_pages"
    assert shown["unreadable_pages"] == [
        {"number": 2, "reason": "picture"},
        {"number": 3, "reason": "broken_text"},
        {"number": 5, "reason": "picture"},
    ]
    # The learner can give another material while this one waits.
    assert other.status_code == 202
    assert [name for name, _, _ in ai.uploads] == [f"material-{other.json()['id']}.txt"]


async def test_the_text_layer_holds_the_text_of_every_page_without_nul_or_lone_surrogates(
    client: httpx.AsyncClient, empty_database: Database
) -> None:
    await give_pdf(client, [NUL_AND_SURROGATE, "Part II", EMPTY])

    pages = await saved_pages(empty_database)
    assert [(p.number, p.text, p.unreadable_reason) for p in pages] == [
        (1, "Cells\ufffd make energy.", None),
        (2, "Part II", None),
        (3, "", None),
    ]


async def test_a_pasted_text_has_a_page_for_each_500_words(
    client: httpx.AsyncClient, empty_database: Database
) -> None:
    words = [f"w{n}" for n in range(1, 1202)]

    await give_text(client, " ".join(words) + "\u0000")

    pages = await saved_pages(empty_database)
    assert [p.text for p in pages] == [
        " ".join(words[:500]) + " ",
        " ".join(words[500:1000]) + " ",
        " ".join(words[1000:]),
    ]


async def test_a_page_that_code_cannot_read_is_unreadable_and_the_others_are_read(
    client: httpx.AsyncClient, empty_database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    extract_text = PageObject.extract_text

    def fail_on_the_second_page(page: PageObject) -> str:
        if page.page_number == 1:
            raise ValueError("A broken font.")
        return extract_text(page)

    monkeypatch.setattr(PageObject, "extract_text", fail_on_the_second_page)

    material_id = await give_pdf(client, ["Cells make energy.", "Cells need food."])

    shown = (await client.get(f"/api/materials/{material_id}")).json()
    assert shown["unreadable_pages"] == [{"number": 2, "reason": "broken_text"}]
    assert [p.text for p in await saved_pages(empty_database)] == ["Cells make energy.", ""]


async def test_a_page_of_mostly_nul_characters_is_broken_text(
    client: httpx.AsyncClient, empty_database: Database
) -> None:
    # The font F3 reads A as NUL.
    nul_page = b"BT /F1 12 Tf 20 100 Td (Cells) Tj /F3 12 Tf (AAAAAAAAAA) Tj ET"

    material_id = await give_pdf(client, ["Cells make energy.", nul_page])

    shown = (await client.get(f"/api/materials/{material_id}")).json()
    assert shown["unreadable_pages"] == [{"number": 2, "reason": "broken_text"}]
    assert [p.text for p in await saved_pages(empty_database)] == ["Cells make energy.", "Cells"]


BROKEN_WORDS = " ".join(["\ue000\ue001\ufffd"] * 500)


async def test_a_pasted_text_of_broken_characters_is_unreadable_with_no_ai_call(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await give_text(client, BROKEN_WORDS)

    assert (await client.get(f"/api/materials/{material_id}")).json()["state"] == "unreadable"
    assert (ai.uploads, ai.requests) == ([], [])


async def test_a_pasted_page_of_broken_characters_is_listed_and_sent_empty_after_a_continue(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    good = " ".join(["Cells"] * 500)
    material_id = await give_text(client, f"{good} {BROKEN_WORDS} Cells need food.")

    shown = (await client.get(f"/api/materials/{material_id}")).json()
    await client.post(f"/api/materials/{material_id}/continue")

    assert shown["unreadable_pages"] == [{"number": 2, "reason": "broken_text"}]
    assert (await client.get(f"/api/materials/{material_id}")).json()["state"] == "ready"
    [(_, sent, _)] = ai.uploads
    assert sent.decode() == f"[Page 1]\n{good} \n[Page 2]\n[Page 3]\nCells need food."


APPEARANCE = b"/AP << /N 9 0 R >>"


def pdf_with_annotations(annotations: bytes, annotation: bytes = b"") -> bytes:
    """A PDF whose page 2 writes "Form" and has these annotations. Object 10 is `annotation`."""
    return pdf_from(
        [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R 5 0 R] /Count 2 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Resources 7 0 R "
            + b"/Contents 4 0 R >>",
            pdf_stream(text_page("Cells make energy.")),
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Resources 7 0 R "
            + b"/Contents 6 0 R /Annots %s >>" % annotations,
            pdf_stream(text_page("Form")),
            b"<< /Font << /F1 8 0 R >> >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            pdf_stream(b"0 0 m 100 100 l S", b"/Type /XObject /Subtype /Form /BBox [0 0 200 200]"),
            annotation or b"null",
        ]
    )


@pytest.mark.parametrize(
    ("annotations", "annotation", "unreadable"),
    [
        (b"[10 0 R]", b"<< /Type /Annot /Subtype /FreeText /Rect [0 0 9 9] %s >>", True),
        (b"[10 0 R]", b"<< /Type /Annot /Subtype /Stamp /Rect [0 0 9 9] %s >>", True),
        (b"[10 0 R]", b"<< /Type /Annot /Subtype /Widget /FT /Tx /Rect [0 0 9 9] %s >>", True),
        (b"[10 0 R]", b"<< /Type /Annot /Subtype /Stamp /F 2 /Rect [0 0 9 9] %s >>", False),
        (b"[10 0 R]", b"<< /Type /Annot /Subtype /Link /Rect [0 0 9 9] %s >>", False),
        (b"[10 0 R]", b"<< /Type /Annot /Subtype /Popup /Rect [0 0 9 9] %s >>", False),
        (b"[10 0 R]", b"<< /Type /Annot /Subtype /Stamp /Rect [0 0 9 9] >>", False),
        (b"[99 0 R (text) 10 0 R]", b"(not an annotation)", False),
        (b"(not a list)", b"", False),
    ],
    ids=[
        "typed note",
        "stamp",
        "filled field",
        "hidden stamp",
        "link",
        "popup",
        "stamp with no appearance",
        "broken annotations",
        "annotations that are no list",
    ],
)
async def test_a_page_with_little_text_and_an_annotation_that_shows_something_is_a_picture(
    client: httpx.AsyncClient, annotations: bytes, annotation: bytes, unreadable: bool
) -> None:
    pdf = pdf_with_annotations(annotations, annotation.replace(b"%s", APPEARANCE))

    material_id = await give_pdf(client, pdf)

    shown = (await client.get(f"/api/materials/{material_id}")).json()
    if unreadable:
        assert (shown["state"], shown["unreadable_pages"]) == (
            "unreadable_pages",
            [{"number": 2, "reason": "picture"}],
        )
    else:
        assert (shown["state"], shown["unreadable_pages"]) == ("ready", [])


async def test_a_failed_save_of_the_text_layer_logs_no_part_of_the_text(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    # Without the cleaning, Postgres refuses the NUL, and the whole write fails.
    monkeypatch.setattr(text_layer, "clean", lambda text: text)

    material_id = await give_text(client, "Darwin\u0000 wrote of finches.")

    assert (await client.get(f"/api/materials/{material_id}")).json()["state"] == "failed"
    assert "The step of the material" in caplog.text
    assert "finches" not in caplog.text
    assert "Darwin" not in caplog.text
