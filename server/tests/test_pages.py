import httpx
import pytest
from pypdf import PageObject

from suro.database import Database
from tests.support import (
    BROKEN,
    DRAWING,
    EMPTY,
    NUL_AND_SURROGATE,
    PICTURE,
    ScriptedAi,
    give_pdf,
    give_text,
    saved_pages,
    text_page,
)


async def test_a_pdf_with_nothing_readable_is_unreadable_with_no_upload_and_no_ai_call(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await give_pdf(client, [PICTURE, DRAWING, EMPTY])

    shown = (await client.get(f"/api/materials/{material_id}")).json()
    assert shown["state"] == "unreadable"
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
