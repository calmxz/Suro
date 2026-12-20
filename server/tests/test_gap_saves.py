from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from suro import judging
from suro.database import Database
from tests.gap_support import answer_try, at_try_question, conversation
from tests.quiz_support import judge_requests, judged, mastery_records, saved_answers, settled
from tests.support import FixedClock, ScriptedAi, ledger_lines, refuse, spend


@pytest.mark.usefixtures("fast_retries")
async def test_a_save_of_a_verdict_on_a_new_try_that_fails_once_keeps_it_and_moves_once(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    material_id = await at_try_question(client, ai)
    ai.scripts["judge"] = [judged()]
    lines = len(await ledger_lines(empty_database, "judge"))
    real = judging.record_verdict
    failures = [refuse]

    async def record_verdict(*args: Any) -> None:
        if failures:
            failures.pop()(*args)
        await real(*args)

    monkeypatch.setattr(judging, "record_verdict", record_verdict)
    await answer_try(client, material_id, "Less.")
    await settled(client, material_id)

    *_, saved = await saved_answers(empty_database)
    assert saved.verdict == "move_on"
    assert (await conversation(empty_database)).state == "quiz"
    assert ("mastery", 2) in await mastery_records(empty_database)
    assert len(await ledger_lines(empty_database, "judge")) == lines + 1


@pytest.mark.usefixtures("fast_retries")
async def test_a_save_of_a_verdict_on_a_new_try_that_reported_a_failure_after_its_commit_counts_once(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    material_id = await at_try_question(client, ai)
    ai.scripts["judge"] = [judged("probe", "Not yet.")]
    real_record, real_transaction = judging.record_verdict, empty_database.transaction
    recorded: list[Any] = []

    async def record_verdict(*args: Any) -> None:
        recorded.append(args)
        await real_record(*args)

    @asynccontextmanager
    async def transaction() -> AsyncGenerator[AsyncSession]:
        async with real_transaction() as db:
            yield db
        if len(recorded) == 1 and recorded[0][0] is db:
            recorded.append("reported")
            raise OSError("The connection dropped after the commit.")

    monkeypatch.setattr(judging, "record_verdict", record_verdict)
    monkeypatch.setattr(empty_database, "transaction", transaction)
    await answer_try(client, material_id, "It stops.")
    await settled(client, material_id)
    monkeypatch.undo()

    assert "reported" in recorded
    assert len([call for call in recorded if call != "reported"]) == 1
    saved = await conversation(empty_database)
    assert (saved.state, saved.gap_concept_id is not None) == ("gap_unclear", True)


@pytest.mark.usefixtures("fast_retries")
async def test_a_verdict_on_a_new_try_that_the_database_always_refuses_moves_nothing(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    material_id = await at_try_question(client, ai)
    ai.scripts["judge"] = [judged()]
    monkeypatch.setattr(judging, "record_verdict", refuse)

    await answer_try(client, material_id, "Less.")
    shown = await settled(client, material_id)

    *_, saved = await saved_answers(empty_database)
    assert (saved.verdict, saved.failure) == (None, "broken")
    assert (shown["state"], shown["quiz"]["unread"]) == ("gap_question", 1)


async def test_a_used_up_budget_refuses_an_answer_of_a_new_try(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await at_try_question(client, ai)
    answers = len(await saved_answers(empty_database))
    calls = len(judge_requests(ai))
    clock.time = datetime(2026, 3, 20, tzinfo=UTC)
    await spend(empty_database, "20", datetime(2026, 3, 12, tzinfo=UTC))

    refused = await answer_try(client, material_id, "Less.")

    assert refused.status_code == 429
    assert "read your answers again on 11 April 2026" in refused.json()["detail"]
    assert len(await saved_answers(empty_database)) == answers
    assert len(judge_requests(ai)) == calls


async def test_an_empty_answer_of_a_new_try_is_refused_before_any_ai_call(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await at_try_question(client, ai)
    asked = len(ai.requests)

    refused = await answer_try(client, material_id, " ")

    assert refused.status_code == 400
    assert len(ai.requests) == asked
