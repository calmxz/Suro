"""The learner corrects a reading during the session. Suro uses it from the next objective on."""

import asyncio
from datetime import timedelta
from typing import Any

import httpx
import pytest

from suro.database import Database
from suro.outside import OcrPage
from tests.objective_support import know, take_quiz
from tests.ocr_support import ScriptedOcr
from tests.pdf_support import PICTURE
from tests.quiz_support import judged, view
from tests.reading_support import TEXT, answer, line_sent, reads, shown
from tests.support import (
    FixedClock,
    HeldAi,
    ScriptedAi,
    ai_reply,
    checks_ended,
    concept,
    give_pdf,
    objective,
    reading_page,
    split_json,
)
from tests.teaching_support import (
    START,
    rated,
    said,
    saved_turns,
    send,
    start_ended,
    tutor_requests,
)

WRONG = "Page 1: It came in 1341. | dates: 1341"
RIGHT = "Page 1: It came in 1347. | dates: 1347"


@pytest.fixture
def ai() -> HeldAi:
    """It holds the replies of a job only after a test names the job."""
    return HeldAi("nothing")


@pytest.fixture
def ocr() -> ScriptedOcr:
    return ScriptedOcr()


async def two_objectives(client: httpx.AsyncClient, ai: ScriptedAi, ocr: ScriptedOcr) -> int:
    """A photo that the model misread, with two objectives on it. The review is open."""
    ocr.replies = [OcrPage(TEXT, 0.99)]
    reads(ai, reading_page(1, "It came in 1341.", dates=["1341"]))
    objectives = [
        objective("O1", [concept("C1", "fact_or_definition", pages=[1])]),
        objective("O2", [concept("C2", pages=[1])]),
    ]
    ai.replies = [ai_reply(split_json(objectives))]
    ai.scripts["tutor_rating"] = rated("weak")
    ai.scripts["tutor_move"] = [said()]
    ai.scripts["judge"] = [judged()]
    return await give_pdf(client, [PICTURE])


async def correct(
    client: httpx.AsyncClient, material_id: int, typed: str = "1347"
) -> httpx.Response:
    return await answer(client, material_id, answer="typed", typed=typed)


async def test_an_answer_in_the_teaching_leaves_the_first_message_and_its_index(
    client: httpx.AsyncClient, empty_database: Database, ai: HeldAi, ocr: ScriptedOcr
) -> None:
    material_id = await two_objectives(client, ai, ocr)
    await start_ended(client, material_id)
    before = (await saved_turns(empty_database))[0].content

    replies = [await correct(client, material_id, text) for text in ("1400", "1347")]
    await send(client, material_id, "My answer.")

    assert [reply.status_code for reply in replies] == [200, 200]
    assert replies[-1].json()["readings"][0]["typed"] == "1347"
    assert (await saved_turns(empty_database))[0].content == before
    assert line_sent(tutor_requests(ai)[-1]) == WRONG


async def test_an_answer_in_the_quiz_reaches_the_next_objective(
    client: httpx.AsyncClient, ai: HeldAi, ocr: ScriptedOcr
) -> None:
    material_id = await two_objectives(client, ai, ocr)
    await know(client, material_id, "O1")
    assert (await view(client, material_id))["state"] == "quiz"

    reply = await correct(client, material_id)
    await take_quiz(client, material_id)
    await start_ended(client, material_id)

    assert reply.status_code == 200
    assert line_sent(tutor_requests(ai)[-1]) == RIGHT


async def test_an_answer_while_suro_writes_is_saved_and_the_reply_goes_on(
    client: httpx.AsyncClient, empty_database: Database, ai: HeldAi, ocr: ScriptedOcr
) -> None:
    material_id = await two_objectives(client, ai, ocr)
    ai.job = "tutor"
    start = asyncio.create_task(client.post(START.format(material_id)))
    await ai.asked.wait()

    reply = await correct(client, material_id)
    ai.release.set()
    await start
    await checks_ended()

    assert reply.status_code == 200
    assert (await shown(client, material_id))["readings"][0]["typed"] == "1347"
    # What Suro saved is what it sent.
    first = (await saved_turns(empty_database))[0].content
    assert ("1341" in first, "1347" in first) == (True, False)
    assert (await view(client, material_id))["state"] == "teaching"


@pytest.mark.parametrize("pause_first", [False, True])
async def test_an_answer_before_or_after_a_pause_reaches_the_same_objective(
    client: httpx.AsyncClient, ai: HeldAi, ocr: ScriptedOcr, clock: FixedClock, *, pause_first: bool
) -> None:
    material_id = await two_objectives(client, ai, ocr)
    await start_ended(client, material_id)
    clock.time += timedelta(hours=pause_first)
    assert (await correct(client, material_id)).status_code == 200
    clock.time += timedelta(hours=not pause_first)

    await send(client, material_id, "I am back.")

    assert line_sent(tutor_requests(ai)[-1]) == RIGHT


async def test_the_learner_can_skip_during_the_session(
    client: httpx.AsyncClient, ai: HeldAi, ocr: ScriptedOcr
) -> None:
    material_id = await two_objectives(client, ai, ocr)
    await start_ended(client, material_id)

    reply = await client.post(f"/api/materials/{material_id}/readings/skip-all")

    assert reply.status_code == 200
    assert [q["answer"] for q in reply.json()["readings"]] == ["skipped"]


CONFIRMED = {"answer": "confirmed", "typed": None}
TYPED = {"answer": "typed", "typed": "1347"}
OPEN = {"answer": None, "typed": None}


@pytest.mark.parametrize(
    ("saved", "late", "status", "kept"),
    [
        # It waited on a dead connection while the learner gave the newer one.
        (CONFIRMED, TYPED | {"seen": OPEN}, 409, CONFIRMED),
        (TYPED, CONFIRMED | {"seen": TYPED | {"typed": "1400"}}, 409, TYPED),
        (TYPED, CONFIRMED | {"seen": TYPED | {"typed": " 1347 "}}, 200, CONFIRMED),
        # The same request again, after its reply got lost.
        (TYPED, TYPED | {"seen": OPEN}, 200, TYPED),
    ],
    ids=["newer answer", "newer text", "the answer that it saw", "the same again"],
)
async def test_a_late_answer_does_not_replace_a_newer_one(
    client: httpx.AsyncClient,
    ai: HeldAi,
    ocr: ScriptedOcr,
    saved: dict[str, Any],
    late: dict[str, Any],
    status: int,
    kept: dict[str, Any],
) -> None:
    material_id = await two_objectives(client, ai, ocr)
    assert (await answer(client, material_id, **saved)).status_code == 200

    reply = await answer(client, material_id, **late)

    assert reply.status_code == status
    [question] = (await shown(client, material_id))["readings"]
    assert {key: question[key] for key in ("answer", "typed")} == kept
