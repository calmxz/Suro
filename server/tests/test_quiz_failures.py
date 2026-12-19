import asyncio
import json

import httpx
import pytest
from sqlalchemy import select

from suro.database import Database
from suro.judging import STUCK_AFTER
from suro.models import MasteryRecord, QuestionVerdict
from suro.outside import TOO_LONG
from tests.quiz_support import (
    READ_AGAIN,
    answer,
    in_quiz,
    judge_requests,
    judged,
    saved_answers,
    settled,
)
from tests.support import FixedClock, Scripted, ScriptedAi, ai_reply, ledger_lines

VERDICT = json.dumps({"reason": "Nothing", "verdict": "move_on"})


async def records(database: Database) -> list:
    async with database.transaction() as db:
        return [
            *(await db.scalars(select(MasteryRecord))).all(),
            *(await db.scalars(select(QuestionVerdict))).all(),
        ]


@pytest.mark.parametrize(
    ("reply", "failure"),
    [
        (ai_reply(VERDICT, stop_reason="max_tokens"), "cut_off"),
        (ai_reply(VERDICT, stop_reason=TOO_LONG), "cut_off"),
        (ai_reply("", stop_reason="refusal", refusal_category="bio"), "refused"),
    ],
    ids=["max_tokens", "too long", "refusal"],
)
async def test_a_judge_call_that_would_fail_again_keeps_no_verdict_and_is_not_read_again(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    reply: Scripted,
    failure: str,
) -> None:
    ai.scripts["judge"] = [reply]
    material_id = await in_quiz(client, ai)
    await answer(client, material_id, "Cells make energy.")

    shown = await settled(client, material_id)
    again = await client.post(READ_AGAIN.format(material_id))

    [saved] = await saved_answers(empty_database)
    assert (saved.verdict, saved.failure) == (None, failure)
    assert shown["quiz"]["unread"] == 0
    assert await records(empty_database) == []
    assert again.status_code == 409
    assert len(await ledger_lines(empty_database, "judge")) == 1


@pytest.mark.parametrize(
    "broken",
    [
        ai_reply('{"reason": "Nothing"}'),
        ai_reply(VERDICT.replace("move_on", "pass")),
        ConnectionError("The network is down."),
    ],
    ids=["no verdict", "unknown verdict", "network error"],
)
async def test_a_broken_judge_call_can_be_read_again(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, broken: Scripted
) -> None:
    ai.scripts["judge"] = [broken, judged()]
    material_id = await in_quiz(client, ai)
    await answer(client, material_id, "Cells make energy.")
    failed = await settled(client, material_id)

    response = await client.post(READ_AGAIN.format(material_id))
    after = await settled(client, material_id)

    assert failed["quiz"]["unread"] == 1
    assert response.status_code == 200
    assert after["quiz"]["unread"] == 0
    [saved] = await saved_answers(empty_database)
    assert (saved.verdict, saved.failure) == ("move_on", None)
    assert len(await ledger_lines(empty_database, "judge")) == 2


async def test_a_verdict_in_any_letter_case_counts(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.scripts["judge"] = [ai_reply(VERDICT.replace("move_on", "Move_On"))]
    material_id = await in_quiz(client, ai)

    await answer(client, material_id, "Cells make energy.")
    await settled(client, material_id)

    [saved] = await saved_answers(empty_database)
    assert saved.verdict == "move_on"


async def test_an_answer_whose_judge_call_was_lost_can_be_read_again_later(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    # A server that stops during the call cancels it, and nothing saves a failure.
    ai.scripts["judge"] = [asyncio.CancelledError(), judged()]
    material_id = await in_quiz(client, ai)
    await answer(client, material_id, "Cells make energy.")
    async with asyncio.timeout(5):
        while True:
            if await ledger_lines(empty_database, "judge"):
                break
            await asyncio.sleep(0.01)

    early = await client.post(READ_AGAIN.format(material_id))
    clock.time += STUCK_AFTER
    lost = await settled(client, material_id)
    response = await client.post(READ_AGAIN.format(material_id))
    after = await settled(client, material_id)

    assert early.status_code == 409
    assert (lost["quiz"]["unread"], response.status_code) == (1, 200)
    [saved] = await saved_answers(empty_database)
    assert saved.verdict == "move_on"
    assert after["quiz"]["unread"] == 0
    assert len(judge_requests(ai)) == 2
