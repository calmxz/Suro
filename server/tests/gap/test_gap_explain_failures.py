import asyncio
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from sqlalchemy import select

from suro.database import Database
from suro.gap import gap_reply
from suro.gap.gap_models import TryQuestion
from suro.models import Learner, TutorConversation
from suro.outside import BROKEN_OFF, Attempt, CancelledWithReply, OutsideServices
from suro.outside.storage import LocalStorage
from suro.teaching import teaching
from tests.gap_support import (
    EXPLAIN,
    ask_explanation,
    conversation,
    explain,
    in_work,
    tried,
    try_questions,
)
from tests.quiz_support import REFUSED, view
from tests.support import (
    FixedClock,
    HeldAi,
    ScriptedAi,
    Streamed,
    ai_reply,
    ledger_lines,
    off_schema,
    open_client,
    refuse,
    spend,
)
from tests.teaching_support import failing_after_commit, saved_turns, tutor_json, tutor_requests

BROKEN = ai_reply("", stop_reason=BROKEN_OFF, attempts=[Attempt("claude-sonnet-5-5", 9, 9, 0, 0)])
FAILURES = {
    "refusal": REFUSED,
    "broken off": Streamed(['{"message": "Foo'], BROKEN),
    "off schema": off_schema(tried().text()),
    "cut off": ai_reply(tutor_json()[:20], stop_reason="max_tokens"),
    "cancelled": CancelledWithReply(BROKEN),
}


@pytest.mark.parametrize("reply", FAILURES.values(), ids=FAILURES.keys())
async def test_a_failed_explanation_costs_once_saves_nothing_and_can_run_again(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, reply: Any
) -> None:
    material_id = await in_work(client, ai)
    ai.scripts["tutor"] = [reply, tried()]
    turns = len(await saved_turns(empty_database))
    lines = len(await ledger_lines(empty_database, "tutor"))

    failed = await explain(client, material_id, None)
    saved = await conversation(empty_database)
    again = await explain(client, material_id, None)

    assert failed[-1]["type"] == "failed"
    assert "bio" not in failed[-1]["detail"]
    assert (saved.state, saved.gap_concept_id is not None) == ("gap_unclear", True)
    assert again[-1]["type"] == "replied"
    assert len(await ledger_lines(empty_database, "tutor")) == lines + 2
    assert len(await saved_turns(empty_database)) == turns + 2
    assert len(await try_questions(empty_database)) == 1


def failing_try_question(failures: list[Any]) -> Any:
    """Stands in for the row of a try question: the database refuses it while failures last."""

    def make(**fields: Any) -> TryQuestion:
        if failures:
            failures.pop()()
        return TryQuestion(**fields)

    return make


@pytest.mark.usefixtures("fast_retries")
async def test_a_save_of_an_explanation_that_fails_once_keeps_it_once(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    material_id = await in_work(client, ai)
    ai.scripts["tutor"] = [tried()]
    turns = len(await saved_turns(empty_database))
    lines = len(await ledger_lines(empty_database, "tutor"))
    monkeypatch.setattr(gap_reply, "TryQuestion", failing_try_question([refuse]))

    replied = await explain(client, material_id, None)

    assert replied[-1]["teaching"]["state"] == "gap_question"
    assert len(await saved_turns(empty_database)) == turns + 2
    assert len(await try_questions(empty_database)) == 1
    assert len(await ledger_lines(empty_database, "tutor")) == lines + 1


@pytest.mark.usefixtures("fast_retries")
async def test_a_save_of_an_explanation_that_always_fails_saves_nothing_and_frees_the_step(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    material_id = await in_work(client, ai)
    ai.scripts["tutor"] = [tried()]
    turns = len(await saved_turns(empty_database))
    lines = len(await ledger_lines(empty_database, "tutor"))

    with monkeypatch.context() as patch:
        patch.setattr(gap_reply, "TryQuestion", failing_try_question([refuse] * 4))
        failed = await explain(client, material_id, None)
    again = await explain(client, material_id, None)

    assert failed[-1] == {
        "type": "failed",
        "detail": "Suro's reply broke off. Try again.",
    }
    assert again[-1]["type"] == "replied"
    assert len(await saved_turns(empty_database)) == turns + 2
    assert len(await try_questions(empty_database)) == 1
    assert len(await ledger_lines(empty_database, "tutor")) == lines + 2


@pytest.mark.usefixtures("fast_retries")
async def test_a_save_of_an_explanation_that_reported_a_failure_after_its_commit_counts_once(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    material_id = await in_work(client, ai)
    ai.scripts["tutor"] = [tried()]
    turns = len(await saved_turns(empty_database))
    lines = len(await ledger_lines(empty_database, "tutor"))

    async def saved(transaction: Any) -> bool:
        async with transaction() as db:
            return bool((await db.scalars(select(TryQuestion))).all())

    transaction, reported = failing_after_commit(empty_database, saved)
    monkeypatch.setattr(empty_database, "transaction", transaction)
    replied = await explain(client, material_id, None)
    monkeypatch.undo()

    assert reported == [True]
    assert replied[-1]["teaching"]["state"] == "gap_question"
    assert len(await saved_turns(empty_database)) == turns + 2
    assert len(await try_questions(empty_database)) == 1
    assert len(await ledger_lines(empty_database, "tutor")) == lines + 1


async def test_two_explanations_at_once_make_one_call(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi()
    held.release.set()
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await in_work(client, held)
        held.scripts["tutor"] = [tried()]
        asked = len(tutor_requests(held))
        # The two requests leave at once, so neither one reads the view first.
        concept_id = (await view(client, material_id))["gap"]["concept_id"]
        held.release.clear()
        held.asked.clear()

        async def request() -> httpx.Response:
            body = {"concept_id": concept_id, "text": None}
            return await client.post(EXPLAIN.format(material_id), json=body)

        first, second = asyncio.create_task(request()), asyncio.create_task(request())
        async with asyncio.timeout(5):
            done, _ = await asyncio.wait([first, second], return_when=asyncio.FIRST_COMPLETED)
        refused = done.pop().result()
        held.release.set()
        replies = await asyncio.gather(first, second)

    assert sorted(reply.status_code for reply in replies) == [200, 409]
    assert refused.json()["detail"] == teaching.BUSY
    assert len(tutor_requests(held)) == asked + 1
    assert len(await try_questions(empty_database)) == 1


async def test_a_used_up_budget_refuses_an_explanation_with_the_reset_date(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await in_work(client, ai)
    asked = len(ai.requests)
    clock.time = datetime(2026, 3, 20, tzinfo=UTC)
    await spend(empty_database, "20", datetime(2026, 3, 12, tzinfo=UTC))

    refused = await ask_explanation(client, material_id, None)

    assert refused.status_code == 429
    assert "teach again on 11 April 2026" in refused.json()["detail"]
    assert len(ai.requests) == asked
    async with empty_database.transaction() as db:
        assert (await db.scalars(select(Learner))).one().step_started_at is None


REFUSAL = FAILURES["refusal"]
CUT_OFF = FAILURES["cut off"]
NO_TEXT_WORDS = {
    "skip refused": (
        None,
        REFUSAL,
        "Suro cannot reply to this. Write what is unclear to you instead.",
    ),
    "skip broken off": (None, FAILURES["broken off"], "Suro's reply broke off. Try again."),
    "skip cut off": (None, CUT_OFF, "Suro's reply grew too long and stopped. Try again."),
    "text refused": (
        "Why food?",
        REFUSAL,
        "Suro cannot reply to this message. Write it in other words.",
    ),
    "text broken off": (
        "Why food?",
        FAILURES["broken off"],
        "Suro's reply broke off. Send your message again.",
    ),
}


@pytest.mark.parametrize(("text", "reply", "detail"), NO_TEXT_WORDS.values(), ids=NO_TEXT_WORDS)
async def test_the_words_of_a_failed_explanation_fit_whether_the_learner_wrote_a_text(
    client: httpx.AsyncClient, ai: ScriptedAi, text: str | None, reply: Any, detail: str
) -> None:
    material_id = await in_work(client, ai)
    ai.scripts["tutor"] = [reply]

    failed = await explain(client, material_id, text)

    assert failed[-1] == {"type": "failed", "detail": detail}


async def test_a_refused_reply_after_the_last_try_says_to_come_back_later(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await in_work(client, ai)
    async with empty_database.transaction() as db:
        (await db.scalars(select(TutorConversation))).one().state = "gap_last"
    ai.scripts["tutor"] = [REFUSAL]

    failed = await explain(client, material_id, None)

    assert failed[-1] == {
        "type": "failed",
        "detail": "Suro cannot teach this concept again now. Come back to it later.",
    }
