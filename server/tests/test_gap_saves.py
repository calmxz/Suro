from datetime import UTC, datetime

import httpx
import pytest

from suro.database import Database
from suro.quiz import quiz_judging
from tests.gap_support import answer_try, at_try_question, conversation
from tests.quiz_support import (
    fail_record_verdict_once,
    judge_requests,
    judged,
    mastery_records,
    report_failure_after_verdict_commit,
    saved_answers,
    settled,
)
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
    fail_record_verdict_once(monkeypatch)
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
    recorded = report_failure_after_verdict_commit(monkeypatch, empty_database)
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
    monkeypatch.setattr(quiz_judging, "record_verdict", refuse)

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
