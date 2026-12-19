from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from suro import judging
from suro.database import Database
from suro.models import MasteryRecord, QuizAnswer
from suro.outside import AiReply
from tests.quiz_support import answer, in_quiz, judge_tasks, saved_answers, settled, until
from tests.support import ScriptedAi, ai_reply, ledger_lines


def refuse(*_: object) -> None:
    raise DBAPIError("INSERT", {}, ValueError("The database refuses the value."))


@pytest.fixture
def fast_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(judging, "SAVE_RETRY_WAITS", (0, 0, 0))


async def mastery_records(database: Database) -> list[tuple[str, int]]:
    async with database.transaction() as db:
        return list((await db.execute(select(MasteryRecord.state, MasteryRecord.tries))).all())


@pytest.mark.usefixtures("fast_retries")
async def test_a_save_of_a_verdict_that_fails_once_keeps_the_verdict(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    material_id = await in_quiz(client, ai)
    real = judging.record_verdict
    failures = [refuse]

    async def record_verdict(*args: Any) -> None:
        if failures:
            failures.pop()(*args)
        await real(*args)

    monkeypatch.setattr(judging, "record_verdict", record_verdict)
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
    real_record, real_transaction = judging.record_verdict, empty_database.transaction
    recorded: list[Any] = []

    async def record_verdict(*args: Any) -> None:
        recorded.append(args)
        await real_record(*args)

    @asynccontextmanager
    async def transaction() -> AsyncGenerator[AsyncSession]:
        async with real_transaction() as db:
            yield db
        # Only the transaction that recorded the verdict, once.
        if len(recorded) == 1 and recorded[0][0] is db:
            recorded.append("reported")
            raise OSError("The connection dropped after the commit.")

    monkeypatch.setattr(judging, "record_verdict", record_verdict)
    monkeypatch.setattr(empty_database, "transaction", transaction)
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
    monkeypatch.setattr(judging, "record_verdict", refuse)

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
        (ai_reply("", stop_reason="refusal", refusal_category="bio"), "refused"),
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
    async def transaction() -> AsyncGenerator[AsyncSession]:
        async with real_transaction() as db:
            yield db
            if any(isinstance(o, QuizAnswer) and o.failure == failure for o in db.dirty):
                raise OSError("The database refuses the value.")

    monkeypatch.setattr(empty_database, "transaction", transaction)
    await answer(client, material_id, "Cells make energy.")
    await until(lambda: not judge_tasks())
    monkeypatch.undo()

    [saved] = await saved_answers(empty_database)
    assert (saved.verdict, saved.failure) == (None, None)
