import asyncio
from datetime import UTC, datetime

import httpx
import pytest

from suro import quiz, teaching
from suro.database import Database
from tests.quiz_support import (
    QUIZ_ANSWERS,
    READ_AGAIN,
    answer,
    in_quiz,
    judge_requests,
    judged,
    saved_answers,
    settled,
    view,
)
from tests.support import FixedClock, ScriptedAi, spend


@pytest.mark.parametrize("text", ["", "  \n\t "])
async def test_an_empty_answer_makes_no_ai_call(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, text: str
) -> None:
    material_id = await in_quiz(client, ai)
    asked = len(ai.requests)

    response = await answer(client, material_id, text)

    assert (response.status_code, response.json()["detail"]) == (400, teaching.EMPTY_MESSAGE)
    assert len(ai.requests) == asked
    assert await saved_answers(empty_database) == []


async def test_an_answer_over_the_limit_is_refused(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await in_quiz(client, ai)

    response = await answer(client, material_id, "x" * (teaching.MESSAGE_LIMIT + 1))

    assert (response.status_code, response.json()["detail"]) == teaching.TOO_LONG_MESSAGE
    assert await saved_answers(empty_database) == []


async def test_an_answer_too_large_by_its_length_is_refused_before_it_is_read(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await in_quiz(client, ai)

    response = await client.post(
        QUIZ_ANSWERS.format(material_id),
        content=b"x",
        headers={"Content-Length": "1000000", "Content-Type": "application/json"},
    )

    assert (response.status_code, response.json()["detail"]) == teaching.TOO_LONG_MESSAGE
    assert await saved_answers(empty_database) == []


async def test_a_used_up_budget_refuses_an_answer_with_the_reset_date(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await in_quiz(client, ai)
    clock.time = datetime(2026, 3, 20, tzinfo=UTC)
    await spend(empty_database, "20", datetime(2026, 3, 12, tzinfo=UTC))

    response = await answer(client, material_id, "Cells make energy.")

    assert response.status_code == 429
    assert "read your answers again on 11 April 2026" in response.json()["detail"]
    assert await saved_answers(empty_database) == []
    assert judge_requests(ai) == []


async def test_a_used_up_budget_refuses_a_read_again(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    ai.scripts["judge"] = [ConnectionError("The network is down.")]
    material_id = await in_quiz(client, ai)
    await answer(client, material_id, "Cells make energy.")
    await settled(client, material_id)
    clock.time = datetime(2026, 3, 20, tzinfo=UTC)
    await spend(empty_database, "20", datetime(2026, 3, 12, tzinfo=UTC))

    response = await client.post(READ_AGAIN.format(material_id))

    assert response.status_code == 429
    assert "read your answers again on 11 April 2026" in response.json()["detail"]
    assert len(judge_requests(ai)) == 1
    [saved] = await saved_answers(empty_database)
    assert saved.failure == "broken"


async def test_two_answers_at_once_for_one_question_save_one_answer_and_make_one_call(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await in_quiz(client, ai)
    question = (await view(client, material_id))["quiz"]["question"]["id"]

    async def send_answer() -> httpx.Response:
        body = {"question_id": question, "text": "Cells make energy."}
        return await client.post(QUIZ_ANSWERS.format(material_id), json=body)

    replies = await asyncio.gather(send_answer(), send_answer())
    await settled(client, material_id)

    assert sorted(reply.status_code for reply in replies) == [200, 409]
    assert len(await saved_answers(empty_database)) == 1
    assert len(judge_requests(ai)) == 1


async def test_an_answer_for_a_question_that_is_not_open_is_refused(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_quiz(client, ai)
    first = (await view(client, material_id))["quiz"]["question"]["id"]
    await answer(client, material_id, "Cells make energy.")

    again = await client.post(
        QUIZ_ANSWERS.format(material_id), json={"question_id": first, "text": "Again."}
    )

    assert (again.status_code, again.json()["detail"]) == (409, quiz.NOT_OPEN)
    await settled(client, material_id)


async def test_two_read_agains_at_once_make_one_call(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["judge"] = [ConnectionError("The network is down."), judged()]
    material_id = await in_quiz(client, ai)
    await answer(client, material_id, "Cells make energy.")
    await settled(client, material_id)

    replies = await asyncio.gather(
        client.post(READ_AGAIN.format(material_id)), client.post(READ_AGAIN.format(material_id))
    )
    await settled(client, material_id)

    refused = next(reply for reply in replies if reply.status_code != 200)
    assert (refused.status_code, refused.json()["detail"]) == (409, quiz.NOTHING_TO_READ)
    assert len(judge_requests(ai)) == 2
