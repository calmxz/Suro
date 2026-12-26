from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from suro.database import Database
from suro.models import QuizAnswer
from suro.outside import AiReply
from suro.quiz import quiz_judging
from tests.quiz_support import (
    REFUSED,
    answer,
    fail_record_verdict_once,
    in_quiz,
    judge_tasks,
    mastery_records,
    report_failure_after_verdict_commit,
    saved_answers,
    settled,
    until,
)
from tests.support import ScriptedAi, ai_reply, ledger_lines, refuse


@pytest.mark.usefixtures("fast_retries")
async def test_a_save_of_a_verdict_that_fails_once_keeps_the_verdict(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    material_id = await in_quiz(client, ai)
    fail_record_verdict_once(monkeypatch)
    await answer(client, material_id, "Cells make energy.")
    await settled(client, material_id)

    [saved] = await saved_answers(empty_database)
    assert saved.verdict == "move_on"
    assert await mastery_records(empty_database) == [("mastery", 1)]
    assert len(await ledger_lines(empty_database, "judge")) == 1


@pytest.mark.usefixtures("fast_retries")
async def test_a_save_of_a_verdict_that_reported_a_failure_after_its_commit_counts_once(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    material_id = await in_quiz(client, ai)
    recorded = report_failure_after_verdict_commit(monkeypatch, empty_database)
    await answer(client, material_id, "Cells make energy.")
    await settled(client, material_id)
    monkeypatch.undo()

    assert "reported" in recorded
    assert len([call for call in recorded if call != "reported"]) == 1
    assert await mastery_records(empty_database) == [("mastery", 1)]


@pytest.mark.usefixtures("fast_retries")
async def test_a_verdict_that_the_database_always_refuses_leaves_the_answer_to_read_again(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    material_id = await in_quiz(client, ai)
    monkeypatch.setattr(quiz_judging, "record_verdict", refuse)

    await answer(client, material_id, "Cells make energy.")
    shown = await settled(client, material_id)

    [saved] = await saved_answers(empty_database)
    assert (saved.verdict, saved.failure) == (None, "broken")
    assert shown["quiz"]["unread"] == 1
    assert await mastery_records(empty_database) == []


@pytest.mark.usefixtures("fast_retries")
@pytest.mark.parametrize(
    ("reply", "failure"),
    [
        (REFUSED, "refused"),
        (ai_reply("{}", stop_reason="max_tokens"), "cut_off"),
    ],
    ids=["refused", "cut off"],
)
async def test_a_refused_or_cut_off_call_whose_save_always_fails_is_not_saved_as_broken(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
    reply: AiReply,
    failure: str,
) -> None:
    ai.scripts["judge"] = [reply]
    material_id = await in_quiz(client, ai)
    real_transaction = empty_database.transaction

    @asynccontextmanager
    async def transaction(*, snapshot: bool = False) -> AsyncGenerator[AsyncSession]:
        async with real_transaction(snapshot=snapshot) as db:
            yield db
            if any(isinstance(o, QuizAnswer) and o.failure == failure for o in db.dirty):
                raise OSError("The database refuses the value.")

    monkeypatch.setattr(empty_database, "transaction", transaction)
    await answer(client, material_id, "Cells make energy.")
    await until(lambda: not judge_tasks())
    monkeypatch.undo()

    [saved] = await saved_answers(empty_database)
    assert (saved.verdict, saved.failure) == (None, None)
