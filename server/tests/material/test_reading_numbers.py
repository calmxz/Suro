"""Small numbers, exponents, amounts, and plurals in the readings of a page."""

from typing import Any

import httpx
import pytest

from tests.material.test_reading_answers import say
from tests.material.test_reading_doubts import MORE, asked
from tests.ocr_support import ScriptedOcr
from tests.reading_support import TEXT, give, index_line, reads
from tests.support import ScriptedAi, give_pdf, reading_page


@pytest.fixture
def ocr() -> ScriptedOcr:
    return ScriptedOcr()


@pytest.mark.parametrize(
    ("line", "text", "items", "answers", "wanted"),
    [
        pytest.param(
            "25 people died on 25 March 1341.",
            "28 people died on 2S March 1341." + MORE,
            {"dates": ["25 March 1341"], "numbers": ["25"]},
            {"25 March 1341": "", "25": "28"},
            "Page 1: 28 people died on 25 March 1341. | dates: 25 March 1341 | numbers: 28",
            id="skipped date",
        ),
        pytest.param(
            "25 people died on 25 March 1341.",
            "28 people died on 2S March 1341." + MORE,
            {"dates": ["25 March 1341"], "numbers": ["25"]},
            {"25 March 1341": None, "25": "28"},
            "Page 1: 28 people died on 25 March 1341. | dates: 25 March 1341 | numbers: 28",
            id="control confirmed date",
        ),
        pytest.param(
            "The late-1960s boom.",
            TEXT,
            {"dates": ["1960"]},
            {"1960": "1980"},
            "Page 1: The late-1980s boom. | dates: 1980",
            id="late",
        ),
        pytest.param(
            "The late-1960s boom.",
            TEXT,
            {"dates": ["1960s"]},
            {"1960s": "1980s", "1960": "1980"},
            "Page 1: The late-1980s boom. | dates: 1980s",
            id="late with the s in the list",
        ),
        pytest.param(
            "It costs P50 a kilo.",
            TEXT,
            {"numbers": ["50"]},
            {"50": "60"},
            "Page 1: It costs P60 a kilo. | numbers: 60",
            id="P50",
        ),
        pytest.param(
            "It costs P50 a kilo.",
            TEXT,
            {"numbers": ["P50"]},
            {"P50": "P60", "50": "60"},
            "Page 1: It costs P60 a kilo. | numbers: P60",
            id="P50 with the P in the list",
        ),
        pytest.param(
            "Markets rise.",
            TEXT,
            {"terms": ["market"]},
            {"market": "marsh"},
            "Page 1: Marshes rise. | terms: marsh",
            id="plural",
        ),
    ],
)
async def test_the_index_after_a_correction(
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


POWERS = [
    pytest.param("About 10⁶ cells.", "About 106 cells.", id="power of ten"),
    pytest.param("The square 5² has 25 tiles.", "The square 52 has 25 tiles.", id="square"),
    pytest.param("About 106 cells.", "About 106 cells.", id="control"),
]


@pytest.mark.parametrize(("line", "text"), POWERS)
async def test_an_exponent_costs_no_second_reading_of_a_pdf_with_text(
    client: httpx.AsyncClient, ai: ScriptedAi, line: str, text: str
) -> None:
    reads(ai, reading_page(1, line))
    await give_pdf(client, [text + MORE.replace("\n", " ")])

    assert ai.jobs() == ["reading_check", "split"]


@pytest.mark.parametrize(("line", "text"), POWERS)
async def test_an_exponent_brings_no_question_on_a_scan(
    client: httpx.AsyncClient, ai: ScriptedAi, ocr: ScriptedOcr, line: str, text: str
) -> None:
    material_id = await give(client, ai, ocr, line, text + MORE)

    assert (await asked(client, material_id), ai.jobs()) == ([], ["reading_check", "split"])


BONDS = "The plan sold 600 million pesos of bonds."
WATER = "The city uses 600 rnillion gallons of water."


@pytest.mark.parametrize(
    ("item", "text", "is_asked"),
    [
        pytest.param(
            "600 thousand pesos", f"{BONDS} A clerk earns 20 thousand a month.", True, id="claim"
        ),
        pytest.param(
            "600 thousand", f"{BONDS} A clerk earns 20 thousand a month.", True, id="no unit"
        ),
        pytest.param(
            "600 billion", f"{BONDS} A clerk earns 20 thousand a month.", True, id="billion"
        ),
        pytest.param(
            "600 billion pesos",
            f"{BONDS} A clerk earns 20 thousand a month.",
            True,
            id="billion pesos",
        ),
        pytest.param(
            "600 billion pesos",
            f"{BONDS} The debt is 9 billion.",
            True,
            id="billion pesos, elsewhere",
        ),
        pytest.param(
            "600 billion", f"{BONDS} The debt is 9 billion.", True, id="billion, elsewhere"
        ),
        pytest.param(
            "600 million gallons", f"{WATER} It has 2 million people.", False, id="gallons"
        ),
    ],
)
async def test_an_amount_with_a_wrong_scale_brings_a_question(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    ocr: ScriptedOcr,
    item: str,
    text: str,
    is_asked: bool,
) -> None:
    material_id = await give(client, ai, ocr, "It says something.", text, numbers=[item])

    assert await asked(client, material_id) == ([item] if is_asked else [])
