import asyncio
import io
from typing import Any

import httpx
import pytest
from pypdf import PdfReader
from sqlalchemy import select

from suro.database import Database
from suro.material import reading
from suro.models import Material
from suro.outside import BROKEN_OFF, AiReply, CancelledWithReply
from tests.pdf_support import PICTURE
from tests.support import (
    ScriptedAi,
    ai_reply,
    give_pdf,
    give_text,
    ledger_lines,
    off_schema,
    reading_json,
    reading_page,
    saved_pages,
    split_json,
)


async def ledger_jobs(database: Database) -> list[str]:
    return [line.job for line in await ledger_lines(database)]


async def test_the_reading_check_reads_the_whole_material_before_the_split_and_saves_each_line(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.scripts["reading_check"] = [
        ai_reply(
            reading_json(
                reading_page(
                    1,
                    "Darwin sails on the Beagle in 1831.",
                    names=["Charles Darwin", "Beagle"],
                    terms=["voyage"],
                    dates=["1831"],
                    numbers=["5"],
                )
            )
        )
    ]

    await give_text(client, "Charles Darwin left on the Beagle in 1831 for a voyage of 5 years.")

    assert ai.jobs() == ["reading_check", "split"]
    reading, split = ai.requests
    assert (reading.model, reading.effort, reading.max_tokens) == (
        "claude-sonnet-5-5",
        "low",
        64000,
    )
    assert reading.output_schema is not None
    content = reading.messages[0]["content"]
    assert content[0] == split.messages[0]["content"][0]
    assert content[0]["source"] == {"type": "file", "file_id": "file_scripted_1"}
    assert "[Page N] marks the start of page N" in content[1]["text"]
    [page] = await saved_pages(empty_database)
    assert (page.line, page.names, page.terms, page.dates, page.numbers, page.not_confirmed) == (
        "Darwin sails on the Beagle in 1831.",
        ["Charles Darwin", "Beagle"],
        ["voyage"],
        ["1831"],
        ["5"],
        [],
    )
    assert await ledger_jobs(empty_database) == ["reading_check", "split"]


@pytest.mark.parametrize(
    "reply",
    [
        ai_reply(stop_reason="refusal", refusal_category="cyber"),
        ai_reply(stop_reason="suro:broken_off"),
        off_schema(reading_json(reading_page(1))),
        ai_reply("{not json"),
        ConnectionError("The network is down."),
    ],
    ids=["refusal", "broken off", "off schema", "invalid JSON", "raises"],
)
async def test_an_unusable_first_reading_fails_the_material_before_the_split_is_paid(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, reply: AiReply | Exception
) -> None:
    ai.scripts["reading_check"] = [reply]

    material_id = await give_text(client, "Cells make energy.")

    assert (await client.get(f"/api/materials/{material_id}")).json()["state"] == "failed"
    assert ai.jobs() == ["reading_check"]
    assert await ledger_jobs(empty_database) == ["reading_check"]
    assert [page.line for page in await saved_pages(empty_database)] == [None]


@pytest.mark.parametrize(
    "reply",
    [ai_reply(stop_reason="suro:too_long", attempts=[]), ai_reply(stop_reason="max_tokens")],
    ids=["too long to read", "too long to write"],
)
async def test_a_material_too_long_for_the_reading_check_shows_as_too_long(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, reply: AiReply
) -> None:
    ai.scripts["reading_check"] = [reply]

    material_id = await give_text(client, "Cells make energy.")

    assert (await client.get(f"/api/materials/{material_id}")).json()["state"] == "too_long"
    assert ai.jobs() == ["reading_check"]
    assert await ledger_jobs(empty_database) == ["reading_check"]
    assert [page.line for page in await saved_pages(empty_database)] == [None]


async def test_lines_for_pages_that_suro_left_out_or_that_do_not_exist_are_ignored(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await give_pdf(client, ["Cells make energy.", PICTURE, "Cells need food."])
    ai.scripts["reading_check"] = [
        ai_reply(
            reading_json(
                reading_page(1, "Energy."),
                reading_page(1, "A second line for page 1."),
                reading_page(2, "A photo of a cell."),
                reading_page(3, "Food."),
                reading_page(4, "A page that the file does not have."),
            )
        )
    ]

    await client.post(f"/api/materials/{material_id}/continue")

    assert [(p.number, p.line) for p in await saved_pages(empty_database)] == [
        (1, "Energy."),
        (2, None),
        (3, "Food."),
    ]
    assert ai.jobs() == ["reading_check", "split"]


MATCHES = [
    ("Charles Darwin sailed.", "names", "charles  DARWIN", True),
    ("Charles\nDarwin sailed.", "names", "Charles Darwin", True),
    ("A \ufb01sh swims.", "terms", "fish", True),
    ("The infor\u00admation flows.", "terms", "information", True),
    ("The infor-\nmation flows.", "terms", "information", True),
    ("A well-\nknown cell.", "terms", "well-known", True),
    ("Darwin\u2019s idea.", "names", "Darwin's", True),
    ("The war of 1914\u20131918.", "dates", "1914-1918", True),
    ("The war of 1914\u20131918.", "dates", "1914", True),
    ("On 12 March 1898 it rained.", "dates", "12 March 1898", True),
    ("In 1898 it rained.", "numbers", "18", False),
    ("It weighs 18.5 kg.", "numbers", "18", False),
    ("It cost 1,000 pesos.", "numbers", "1,000", True),
    ("It cost 1,000 pesos.", "numbers", "000", False),
    ("It has 18 parts.", "numbers", "18", True),
    ("A rise of 50 % in cells.", "numbers", "50%", True),
    ("It cost $ 3.", "numbers", "$3", True),
    ("A rise of 50% in cells.", "numbers", "50 %", True),
    ("In 18 98 it rained.", "dates", "1898", False),
    ("On 12.03.1898 it rained.", "dates", "1898", True),
    ("In 03.1898 it rained.", "dates", "1898", True),
    ("In 11898 it rained.", "dates", "1898", False),
    ("On 12.03.1898 it rained.", "numbers", "1898", False),
    ("It cost 1,898 pesos.", "numbers", "18", False),
    ("Plant cells make energy.", "terms", "cell", True),
    ("Two theories of cells.", "terms", "theory", True),
    ("Cells make energy.", "names", "Darwin", False),
    ("World War II ended.", "names", "World War I", False),
    ("Henry VIII ruled.", "names", "Henry VII", False),
    ("It is unsafe.", "terms", "safe", False),
    ("Tie the rope.", "terms", "hero", False),
    ("Dar win sailed.", "names", "Darwin", True),
    ("Darwin's idea.", "names", "Darwin", True),
    ("Two classes met.", "terms", "class", True),
    ("Cells (and) energy.", "terms", "cells", True),
]


@pytest.mark.parametrize(("text", "kind", "item", "found"), MATCHES)
async def test_code_finds_an_item_in_the_text_of_its_page_written_the_same_way(
    client: httpx.AsyncClient, ai: ScriptedAi, text: str, kind: str, item: str, found: bool
) -> None:
    ai.scripts["reading_check"] = [ai_reply(reading_json(reading_page(1) | {kind: [item]}))]

    await give_text(client, text)

    assert ("reading_check_again" not in ai.jobs()) == found


@pytest.mark.parametrize(("text", "found"), [("It rained in 1898.", True), ("It rained.", False)])
async def test_code_finds_each_number_of_a_line_in_the_text_of_its_page(
    client: httpx.AsyncClient, ai: ScriptedAi, text: str, found: bool
) -> None:
    ai.scripts["reading_check"] = [ai_reply(reading_json(reading_page(1, "Rain in 1898.")))]

    await give_text(client, text)

    assert ("reading_check_again" not in ai.jobs()) == found


async def test_the_pages_that_disagree_are_read_again_once_together_and_alone(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.scripts["reading_check"] = [
        ai_reply(
            reading_json(
                reading_page(1, "Darwin.", names=["Darwin"]),
                reading_page(2, "Wallace.", names=["Wallace"]),
            )
        )
    ]
    ai.scripts["reading_check_again"] = [
        ai_reply(
            reading_json(
                reading_page(1, "Darwin again.", names=["Darwin"]),
                reading_page(2, "Seven finches.", numbers=["7"]),
            )
        )
    ]

    await give_pdf(client, ["Darwin sailed.", "Darwin saw finches.", "Darwin came home."])

    assert ai.jobs() == ["reading_check", "reading_check_again", "split"]
    again = ai.requests[1]
    assert (again.model, again.effort, again.output_schema) == (
        "claude-sonnet-5-5",
        "low",
        ai.requests[0].output_schema,
    )
    data, media_type = ai.document(again)
    assert media_type == "application/pdf"
    sent = PdfReader(io.BytesIO(data)).pages
    assert [page.extract_text() for page in sent] == ["Darwin saw finches.", "Darwin came home."]
    task = again.messages[0]["content"][1]["text"]
    assert 'Page 1: "Wallace"' in task
    assert "Page 2: no entry" in task
    pages = await saved_pages(empty_database)
    assert [(p.line, p.names, p.numbers, p.not_confirmed) for p in pages] == [
        ("Darwin.", ["Darwin"], [], []),
        ("Darwin again.", ["Darwin"], [], []),
        ("Seven finches.", [], ["7"], ["7"]),
    ]


async def test_the_second_reading_of_a_text_gets_only_the_pages_that_disagree(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    words = [f"w{n}" for n in range(1, 1202)]
    ai.scripts["reading_check"] = [
        ai_reply(
            reading_json(
                reading_page(1),
                reading_page(2, names=["Wallace"]),
                reading_page(3),
            )
        )
    ]

    await give_text(client, " ".join(words))

    data, media_type = ai.document(ai.requests[1])
    assert media_type == "text/plain"
    assert data.decode() == "[Page 1]\n" + " ".join(words[500:1000]) + " "
    assert "[Page N] marks the start of page N" in ai.requests[1].messages[0]["content"][1]["text"]


@pytest.mark.parametrize(
    "reply",
    [
        ai_reply(stop_reason="refusal", refusal_category="cyber"),
        ai_reply(stop_reason="max_tokens"),
        ai_reply(stop_reason="suro:broken_off"),
        off_schema(reading_json(reading_page(1, "Darwin sails."))),
        ai_reply("{not json"),
        ai_reply(reading_json()),
        ConnectionError("The network is down."),
    ],
    ids=["refusal", "max_tokens", "broken off", "off schema", "invalid JSON", "no pages", "raises"],
)
async def test_a_failed_second_reading_keeps_the_first_lines_and_the_split_goes_on(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, reply: AiReply | Exception
) -> None:
    ai.scripts["reading_check"] = [
        ai_reply(reading_json(reading_page(1, "Wallace sails.", names=["Wallace"])))
    ]
    ai.scripts["reading_check_again"] = [reply]

    material_id = await give_text(client, "Darwin sails.")

    assert (await client.get(f"/api/materials/{material_id}")).json()["state"] == "ready"
    [page] = await saved_pages(empty_database)
    assert (page.line, page.names, page.not_confirmed) == (
        "Wallace sails.",
        ["Wallace"],
        ["Wallace"],
    )
    assert await ledger_jobs(empty_database) == ["reading_check", "reading_check_again", "split"]


async def test_a_nul_character_in_a_reading_does_not_throw_it_away(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.scripts["reading_check"] = [
        ai_reply(reading_json(reading_page(1, "Cells\u0000 make energy.", terms=["ce\u0000lls"])))
    ]

    await give_text(client, "Cells make energy.")

    [page] = await saved_pages(empty_database)
    assert (page.line, page.terms, page.not_confirmed) == ("Cells make energy.", ["cells"], [])
    assert ai.jobs() == ["reading_check", "split"]


async def test_each_disagreement_is_logged_without_the_text_of_the_material(
    client: httpx.AsyncClient, ai: ScriptedAi, caplog: pytest.LogCaptureFixture
) -> None:
    ai.scripts["reading_check"] = [
        ai_reply(reading_json(reading_page(1, "Wallace sails.", names=["Wallace", "Darwin"])))
    ]
    ai.scripts["reading_check_again"] = [
        ai_reply(reading_json(reading_page(1, "Wallace sails.", names=["Wallace"])))
    ]

    material_id = await give_text(client, "Darwin sails.")

    assert f"page 1 of the material {material_id} disagrees" in caplog.text
    assert "1 of 2 items not found" in caplog.text
    assert f"page 1 of the material {material_id} has 1 items not confirmed" in caplog.text
    assert "Wallace" not in caplog.text
    assert "sails" not in caplog.text


async def test_no_reply_holds_the_index_or_the_text_layer(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["reading_check"] = [
        ai_reply(reading_json(reading_page(1, "Darwin sails far.", names=["Beagle"])))
    ]

    started = await client.post("/api/materials/text", json={"text": "Darwin on the Beagle."})
    shown = await client.get(f"/api/materials/{started.json()['id']}")

    assert "reading_check" in ai.jobs()
    for reply in (started.text, shown.text):
        assert "Darwin" not in reply
        assert "Beagle" not in reply


async def test_a_cancelled_second_reading_keeps_the_first_lines_and_its_cost_and_stays_cancelled(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.scripts["reading_check"] = [
        ai_reply(reading_json(reading_page(1, "Wallace sails.", names=["Wallace"])))
    ]
    ai.scripts["reading_check_again"] = [CancelledWithReply(ai_reply(stop_reason=BROKEN_OFF))]

    give = asyncio.create_task(give_text(client, "Darwin sails."))
    with pytest.raises(asyncio.CancelledError):
        await give

    [page] = await saved_pages(empty_database)
    assert (page.line, page.not_confirmed) == ("Wallace sails.", ["Wallace"])
    lines = await ledger_lines(empty_database)
    assert [(line.job, line.output_tokens) for line in lines] == [
        ("reading_check", 1000),
        ("reading_check_again", 1000),
    ]
    assert "split" not in ai.jobs()


async def test_a_cancelled_first_reading_keeps_its_cost_frees_the_owner_and_stays_cancelled(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.scripts["reading_check"] = [
        CancelledWithReply(ai_reply(stop_reason=BROKEN_OFF)),
        ai_reply(reading_json(reading_page(1))),
    ]

    give = asyncio.create_task(give_text(client, "Darwin sails."))
    with pytest.raises(asyncio.CancelledError):
        await give
    again = await client.post("/api/materials/text", json={"text": "Cells."})

    async with empty_database.transaction() as db:
        cancelled = (await db.scalars(select(Material).order_by(Material.id))).first()
    lines = await ledger_lines(empty_database)
    assert cancelled is not None
    assert cancelled.status == "failed"
    first = lines[0]
    assert (first.material_id, first.job, first.output_tokens) == (
        cancelled.id,
        "reading_check",
        1000,
    )
    assert again.status_code == 202


async def test_a_failed_save_of_the_second_reading_keeps_the_first_lines_and_the_split_goes_on(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    save = reading.save
    saves = 0

    async def fail_the_second_save(*args: Any) -> None:
        nonlocal saves
        saves += 1
        if saves == 2:
            raise OSError("The database is gone.")
        await save(*args)

    monkeypatch.setattr(reading, "save", fail_the_second_save)
    ai.scripts["reading_check"] = [
        ai_reply(reading_json(reading_page(1, "Wallace sails.", names=["Wallace"])))
    ]

    material_id = await give_text(client, "Darwin sails.")

    assert (await client.get(f"/api/materials/{material_id}")).json()["state"] == "ready"
    [page] = await saved_pages(empty_database)
    assert (page.line, page.not_confirmed) == ("Wallace sails.", ["Wallace"])
    assert ai.jobs() == ["reading_check", "reading_check_again", "split"]


@pytest.mark.parametrize("line", ["", " \n "])
async def test_an_empty_line_for_a_page_with_text_is_read_again_and_never_replaces_a_first_line(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, line: str
) -> None:
    ai.scripts["reading_check"] = [
        ai_reply(
            reading_json(reading_page(1, line), reading_page(2, "Wallace.", names=["Wallace"]))
        )
    ]
    ai.scripts["reading_check_again"] = [
        ai_reply(reading_json(reading_page(1, "Darwin."), reading_page(2, line)))
    ]
    words = [f"w{n}" for n in range(1, 1001)]

    await give_text(client, " ".join(words))

    assert ai.jobs() == ["reading_check", "reading_check_again", "split"]
    task = ai.requests[1].messages[0]["content"][1]["text"]
    assert "Page 1: no entry" in task
    pages = await saved_pages(empty_database)
    assert [(p.line, p.not_confirmed) for p in pages] == [
        ("Darwin.", []),
        ("Wallace.", ["Wallace"]),
    ]


async def test_a_lone_surrogate_in_a_reading_or_a_split_does_not_throw_the_reply_away(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    # json.dumps writes the lone surrogate as the escape \ud800, as a model can.
    ai.scripts["reading_check"] = [ai_reply(reading_json(reading_page(1, "Cells\ud800.")))]
    ai.replies = [ai_reply(split_json(session_name="Cells\ud800"))]

    material_id = await give_text(client, "Cells make energy.")

    shown = (await client.get(f"/api/materials/{material_id}")).json()
    assert (shown["state"], shown["session_name"]) == ("ready", "Cells\ufffd")
    assert [p.line for p in await saved_pages(empty_database)] == ["Cells\ufffd."]


async def test_a_number_written_alike_in_the_line_and_on_the_page_agrees(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["reading_check"] = [
        ai_reply(reading_json(reading_page(1, "An area of 10\u00b2 m.")))
    ]

    await give_text(client, "The area is 10\u00b2 m.")

    assert ai.jobs() == ["reading_check", "split"]


async def test_a_second_line_with_more_items_not_found_keeps_the_first_line(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.scripts["reading_check"] = [
        ai_reply(reading_json(reading_page(1, "Wallace sails.", names=["Wallace"])))
    ]
    ai.scripts["reading_check_again"] = [
        ai_reply(reading_json(reading_page(1, "Huxley sails.", names=["Huxley", "Wallace"])))
    ]

    await give_text(client, "Darwin sails.")

    [page] = await saved_pages(empty_database)
    assert (page.line, page.not_confirmed) == ("Wallace sails.", ["Wallace"])
