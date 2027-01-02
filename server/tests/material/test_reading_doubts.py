"""Which readings of a scan bring a question, and how far a correction of a number reaches."""

from typing import Any

import httpx
import pytest

from tests.material.test_reading_answers import say
from tests.ocr_support import ScriptedOcr
from tests.reading_support import give, index_line, shown
from tests.support import ScriptedAi

# A page with fewer than 20 letters counts as one with no text, and brings no question.
MORE = "\nEvery learner must read this page with care."


@pytest.fixture
def ocr() -> ScriptedOcr:
    return ScriptedOcr()


async def asked(client: httpx.AsyncClient, material_id: int) -> list[str]:
    return [q["read"] for q in (await shown(client, material_id))["readings"]]


@pytest.mark.parametrize(
    ("line", "text", "items", "answers", "wanted"),
    [
        (
            "It came in March 1341.",
            "The plague came in March 1347.",
            {"dates": ["March 1341"]},
            {"March 1341": "", "1341": "1347"},
            "Page 1: It came in March 1347. | dates: March 1347",
        ),
        (
            "A sack is 25 kg.",
            "Each sack has a mass of 28 kg.",
            {"numbers": ["25 kg"]},
            {"25 kg": "", "25": "28"},
            "Page 1: A sack is 28 kg. | numbers: 28 kg",
        ),
    ],
    ids=["date", "unit"],
)
async def test_a_correction_inside_a_longer_skipped_item_changes_the_index(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    ocr: ScriptedOcr,
    line: str,
    text: str,
    items: dict[str, Any],
    answers: dict[str, str | None],
    wanted: str,
) -> None:
    material_id = await give(client, ai, ocr, line, text, **items)
    assert await asked(client, material_id) == list(answers)

    await say(client, material_id, answers)

    assert await index_line(client, ai, material_id) == wanted


@pytest.mark.parametrize(
    ("line", "items", "answers", "wanted"),
    [
        (
            "It began in mid-1341.",
            {"dates": ["1341"]},
            {"1341": "1347"},
            "Page 1: It began in mid-1347. | dates: 1347",
        ),
        (
            "It shows pre-1341 Europe.",
            {"dates": ["1341"]},
            {"1341": "1347"},
            "Page 1: It shows pre-1347 Europe. | dates: 1347",
        ),
        (
            "Ipinahayag ito noong ika-12 ng Hunyo.",
            {"dates": ["12 ng Hunyo"]},
            {"12 ng Hunyo": "13 ng Hunyo", "12": "13"},
            "Page 1: Ipinahayag ito noong ika-13 ng Hunyo. | dates: 13 ng Hunyo",
        ),
        (
            "Ipinahayag ito noong ika-12 ng Hunyo.",
            {"numbers": ["12"]},
            {"12": "13"},
            "Page 1: Ipinahayag ito noong ika-13 ng Hunyo. | numbers: 13",
        ),
        (
            "The rent is P1,500.",
            {"numbers": ["1,500"]},
            {"1,500": "1,800"},
            "Page 1: The rent is P1,800. | numbers: 1,800",
        ),
        (
            "The rent is USD1,500.",
            {"numbers": ["1,500"]},
            {"1,500": "1,800"},
            "Page 1: The rent is USD1,800. | numbers: 1,800",
        ),
    ],
    ids=["mid", "pre", "ika date", "ika number", "P", "USD"],
)
async def test_a_corrected_number_after_letters_changes_the_line_too(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    ocr: ScriptedOcr,
    line: str,
    items: dict[str, Any],
    answers: dict[str, str | None],
    wanted: str,
) -> None:
    material_id = await give(client, ai, ocr, line, **items)

    await say(client, material_id, answers)

    assert await index_line(client, ai, material_id) == wanted


@pytest.mark.parametrize(
    ("text", "items"),
    [
        ("Vitamin B is a nutrient.", {"terms": ["Vitamin A"]}),
        ("World War II began. I think so.", {"names": ["World War I"]}),
        ("On 15 March 1347 and on 5 April.", {"dates": ["5 March 1347"]}),
        ("A sack is 25 kg and 20 cm wide.", {"numbers": ["20 kg"]}),
    ],
    ids=["vitamin", "war", "date", "unit"],
)
async def test_a_wrong_item_of_several_words_brings_a_question(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    ocr: ScriptedOcr,
    text: str,
    items: dict[str, list[str]],
) -> None:
    [[item]] = items.values()
    # The control: Suro asks about a word that the page does not have.
    items = items | {"names": [*items.get("names", []), "Milan"]}
    material_id = await give(client, ai, ocr, "It says something.", text + MORE, **items)

    assert set(await asked(client, material_id)) == {item, "Milan"}


@pytest.mark.parametrize(
    ("text", "items"),
    [
        ("It fell in Paris.\nThat is in France today.", {"names": ["Paris, France"]}),
        ("March 3\n1341", {"dates": ["March 3, 1341"]}),
    ],
    ids=["place", "date"],
)
async def test_a_comma_in_an_item_of_several_words_brings_no_question(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    ocr: ScriptedOcr,
    text: str,
    items: dict[str, list[str]],
) -> None:
    material_id = await give(client, ai, ocr, "It says something.", text + MORE, **items)

    assert await asked(client, material_id) == []


@pytest.mark.parametrize(
    ("line", "text", "number"),
    [
        ("Use 12½ cups of flour.", "Use 12 1/2 cups of flour.", "121"),
        ("A liter has 10⁶ cells.", "A liter has 10^6 cells.", "106"),
        ("Plants take in CO₂.", "Plants take in COz.", "2"),
    ],
    ids=["fraction", "power", "formula"],
)
async def test_no_question_is_on_a_number_that_the_line_does_not_write(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    ocr: ScriptedOcr,
    line: str,
    text: str,
    number: str,
) -> None:
    assert number not in line
    material_id = await give(client, ai, ocr, line, text + MORE)

    assert number not in await asked(client, material_id)
