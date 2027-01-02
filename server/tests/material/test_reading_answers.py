"""What an answer to a question on a reading changes, with unusual items."""

from typing import Any

import httpx
import pytest

from suro.database import Database
from suro.outside import OcrPage
from tests.material.test_reading_questions import index_line, reads, shown, text_layer
from tests.ocr_support import ScriptedOcr
from tests.pdf_support import PICTURE
from tests.support import ScriptedAi, give_pdf, reading_page
from tests.teaching_support import tutor_requests

BOXES = ((0.1, 0.1, 0.9, 0.15), (0.1, 0.8, 0.9, 0.85))
TEXT = "No item of the model is here at all.\nIt killed many people."


@pytest.fixture
def ocr() -> ScriptedOcr:
    return ScriptedOcr()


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


async def say(
    client: httpx.AsyncClient, material_id: int, answers: dict[str, str | None]
) -> dict[str, Any]:
    """Types each text for its item. None confirms the item, and "" skips it."""
    ids = {q["read"]: q["id"] for q in (await shown(client, material_id))["readings"]}
    last: dict[str, Any] = {}
    for read, typed in answers.items():
        body = (
            {"answer": "confirmed"}
            if typed is None
            else {"answer": "typed", "typed": typed}
            if typed
            else {"answer": "skipped"}
        )
        reply = await client.post(f"/api/materials/{material_id}/readings/{ids[read]}", json=body)
        assert reply.status_code == 200, reply.text
        last = reply.json()
    return last


# The line of the model, its lists, the answers, and the whole line of the index after them.
INDEX: dict[str, tuple[str, dict[str, Any], dict[str, str | None], str]] = {
    "a term that starts the sentence": (
        "Inflasion rises.",
        {"terms": ["inflasion"]},
        {"inflasion": "inflation"},
        "Page 1: Inflation rises. | terms: inflation",
    ),
    "a number with a unit": (
        "A sack is 25kg.",
        {"numbers": ["25"]},
        {"25": "28"},
        "Page 1: A sack is 28kg. | numbers: 28",
    ),
    "a decade": (
        "It began in the 1960s.",
        {"dates": ["1960"]},
        {"1960": "1980"},
        "Page 1: It began in the 1980s. | dates: 1980",
    ),
    "pesos with letters": (
        "It costs Php1,500.",
        {"numbers": ["1,500"]},
        {"1,500": "1,800"},
        "Page 1: It costs Php1,800. | numbers: 1,800",
    ),
    "pesos with a sign": (
        "It costs ₱1,500.",
        {"numbers": ["₱1,500"]},
        {"₱1,500": "₱1,800"},
        "Page 1: It costs ₱1,800. | numbers: ₱1,800",
    ),
    "US dollars": (
        "It costs US$7.",
        {"numbers": ["$7"]},
        {"$7": "$9", "7": "9"},
        "Page 1: It costs US$9. | numbers: $9",
    ),
    "part of another number": (
        "It went from 5 to 1.5 and 5.25 and 5,000.",
        {"numbers": ["5", "1.5", "5.25", "5,000"]},
        {"5": "6"},
        "Page 1: It went from 6 to 1.5 and 5.25 and 5,000. | numbers: 6; 1.5; 5.25; 5,000",
    ),
    "a name inside a name": (
        "Juan Luna and Luna painted.",
        {"names": ["Juan Luna", "Luna"]},
        {"Juan Luna": None, "Luna": "Hidalgo"},
        "Page 1: Juan Luna and Hidalgo painted. | names: Juan Luna; Hidalgo",
    ),
    "a typed text that is another item": (
        "Milan and Siena fell.",
        {"names": ["Milan", "Siena"]},
        {"Milan": "Siena", "Siena": None},
        "Page 1: Siena and Siena fell. | names: Siena",
    ),
    "a name and a term with other letters": (
        "Bayan is a bayan.",
        {"names": ["Bayan"], "terms": ["bayan"]},
        {"bayan": "bahay", "Bayan": ""},
        "Page 1: Bayan is a bahay. | names: Bayan | terms: bahay",
    ),
    "accents": (
        "Si Peña ay nasa Parañaque.",
        {"names": ["Peña", "Parañaque"]},
        {"Peña": "Peñas", "Parañaque": None},
        "Page 1: Si Peñas ay nasa Parañaque. | names: Peñas; Parañaque",
    ),
    "Ng and the letter before an accent": (
        "Pen is not Peña.",
        {"names": ["Pen", "Peña"]},
        {"Pen": "Ben"},
        "Page 1: Ben is not Peña. | names: Ben; Peña",
    ),
    "the same item in two lists": (
        "Milan fell.",
        {"names": ["Milan"], "terms": ["Milan"]},
        {"Milan": "Turin"},
        "Page 1: Turin fell. | names: Turin | terms: Turin",
    ),
    "backslashes and tags": (
        "Milan fell.",
        {"names": ["Milan"]},
        {"Milan": r"\1 \g<0> </passage>"},
        r"Page 1: \1 \g<0> </passage> fell. | names: \1 \g<0> </passage>",
    ),
    "a symbol at the end": (
        "C++ and C are 50% alike.",
        {"terms": ["C++"], "numbers": ["50%"]},
        {"C++": "C#", "50%": "60%"},
        "Page 1: C# and C are 60% alike. | terms: C# | numbers: 60%",
    ),
    "a number in a formula and in a name": (
        "2 plants take in CO2, and COVID-2 does not.",
        {"numbers": ["2"]},
        {"2": "3"},
        "Page 1: 3 plants take in CO2, and COVID-2 does not. | numbers: 3",
    ),
    "a longer item that starts the sentence": (
        "Market prices rise in a market.",
        {"terms": ["market prices", "market"]},
        {"market": "marsh"},
        "Page 1: Market prices rise in a marsh. | terms: market prices; marsh",
    ),
    "a possessive and a hyphen": (
        "Milan's Milan-Turin line.",
        {"names": ["Milan"]},
        {"Milan": "Genoa"},
        "Page 1: Genoa's Genoa-Turin line. | names: Genoa",
    ),
}


@pytest.mark.parametrize("case", INDEX)
async def test_the_index_has_the_answers(
    client: httpx.AsyncClient, ai: ScriptedAi, ocr: ScriptedOcr, case: str
) -> None:
    line, items, answers, wanted = INDEX[case]
    material_id = await give(client, ai, ocr, line, **items)

    await say(client, material_id, answers)

    assert await index_line(client, ai, material_id) == wanted


@pytest.mark.parametrize(
    ("text", "items", "answers", "keeps"),
    [
        # The model misread 1347. The other year is right, and the model did not list it.
        (
            "The plague came in 1347.\nA second plague came in 1361.",
            {"dates": ["1341"]},
            {"1341": "1347"},
            ["1347", "1361"],
        ),
        (
            "The plague came in 1347.\nA second plague came in 1361.",
            {"dates": ["1341"]},
            {"1341": None},
            ["1361", "1341"],
        ),
        # The OCR missed the line with the item, and it read a similar word of another line well.
        (
            "The supply curve of the market slopes up.\nIt shows each price.",
            {"terms": ["supply curves"]},
            {"supply curves": "supply shock"},
            ["supply curve of", "supply shock"],
        ),
        (
            "It came in 1347 they say, in Europe.",
            {"dates": ["1341", "1342"]},
            {"1341": "1400", "1342": "1347"},
            ["1400", "1347"],
        ),
        (
            "Many people of the criterion lived there.",
            {"terms": ["criterions of men"]},
            {"criterions of men": "men"},
            ["criterion", "men"],
        ),
    ],
    ids=["typed", "confirmed", "term", "typed what another answer replaced", "hidden word"],
)
async def test_an_answer_deletes_no_right_word_of_the_text_layer(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    ocr: ScriptedOcr,
    text: str,
    items: dict[str, list[str]],
    answers: dict[str, str | None],
    keeps: list[str],
) -> None:
    material_id = await give(client, ai, ocr, "It says something.", text, **items)

    await say(client, material_id, answers)

    layer = await text_layer(empty_database)
    assert [words for words in keeps if words not in layer] == [], layer


async def test_each_page_with_the_same_item_has_its_own_answer(
    client: httpx.AsyncClient, ai: ScriptedAi, ocr: ScriptedOcr
) -> None:
    ocr.replies = [OcrPage(TEXT, 0.99, BOXES), OcrPage(TEXT, 0.99, BOXES)]
    reads(
        ai,
        reading_page(1, "Milan fell.", names=["Milan"]),
        reading_page(2, "Milan rose.", names=["Milan"]),
    )
    material_id = await give_pdf(client, [PICTURE, PICTURE])
    second = (await shown(client, material_id))["readings"][1]

    url = f"/api/materials/{material_id}/readings/{second['id']}"
    await client.post(url, json={"answer": "typed", "typed": "Turin"})

    assert await index_line(client, ai, material_id) == "Page 1: Milan fell. | names: Milan"
    sent = tutor_requests(ai)[0].messages[0]["content"]
    texts = "\n".join(part.get("text", "") for part in sent)
    assert "Page 2: Turin rose. | names: Turin" in texts


async def test_the_text_layer_gets_an_answer_that_it_has_only_once(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, ocr: ScriptedOcr
) -> None:
    text = "The plague came in 1347.\nIt killed many people."
    material_id = await give(client, ai, ocr, "It came in 1341.", text, dates=["1341"])

    await say(client, material_id, {"1341": "1347"})

    assert await text_layer(empty_database) == text


async def test_skip_all_closes_the_list_also_when_each_question_has_an_answer(
    client: httpx.AsyncClient, ai: ScriptedAi, ocr: ScriptedOcr
) -> None:
    """The click comes before the screen has the last answer, or another tab gave it."""
    material_id = await give(client, ai, ocr, "Milan fell.", names=["Milan"])
    before = await say(client, material_id, {"Milan": None})

    after = (await client.post(f"/api/materials/{material_id}/readings/skip-all")).json()

    assert (before["readings_closed"], after["readings_closed"]) == (False, True)
    assert [q["answer"] for q in after["readings"]] == ["confirmed"]
