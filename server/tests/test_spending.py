import json
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import httpx
import pytest
from anthropic.types.beta import BetaMessage
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from suro import saving
from suro.database import Database
from suro.ledger import ask, cost
from suro.models import Learner
from suro.outside import Attempt, OutsideServices
from suro.outside.anthropic import reply_from_message
from suro.outside.storage import LocalStorage
from tests.support import (
    FixedClock,
    ScriptedAi,
    ai_reply,
    give_text,
    ledger_lines,
    spend,
    split_json,
    split_request,
)


def fallback_message() -> BetaMessage:
    """Sonnet 5.5 declines in the middle of its output, and Sonnet 5 continues the text."""
    text = split_json()
    return BetaMessage.model_validate(
        {
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": "claude-sonnet-5",
            "content": [
                {"type": "text", "text": text[:40]},
                {
                    "type": "fallback",
                    "from": {"model": "claude-sonnet-5-5"},
                    "to": {"model": "claude-sonnet-5"},
                    "trigger": {"type": "refusal", "category": "cyber"},
                },
                {"type": "text", "text": text[40:]},
            ],
            "stop_reason": "end_turn",
            "stop_details": None,
            # The top-level usage is only the last attempt.
            "usage": {
                "input_tokens": 12_000,
                "output_tokens": 20_000,
                "cache_creation_input_tokens": 0,
                "cache_read_input_tokens": 4_000,
                "iterations": [
                    {
                        "type": "message",
                        "model": "claude-sonnet-5-5",
                        "input_tokens": 10_000,
                        "output_tokens": 1_000,
                        "cache_creation_input_tokens": 0,
                        "cache_read_input_tokens": 4_000,
                    },
                    {
                        "type": "fallback_message",
                        "model": "claude-sonnet-5",
                        "input_tokens": 12_000,
                        "output_tokens": 20_000,
                        "cache_creation_input_tokens": 0,
                        "cache_read_input_tokens": 4_000,
                    },
                ],
            },
        }
    )


async def test_a_fallback_reply_counts_the_tokens_of_every_attempt_at_its_own_price(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.replies = [
        reply_from_message(fallback_message(), model_asked="claude-sonnet-5-5", request_id="req_1")
    ]

    material_id = await give_text(client)

    assert (await client.get(f"/api/materials/{material_id}")).json()["state"] == "ready"
    [line] = await ledger_lines(empty_database, job="split")
    assert (line.model_asked, line.model_served, line.effort) == (
        "claude-sonnet-5-6",
        "claude-sonnet-5",
        "medium",
    )
    assert (line.input_tokens, line.output_tokens) == (22_000, 21_000)
    assert (line.cache_write_tokens, line.cache_read_tokens) == (0, 8_000)
    # Sonnet 5.5: 10,000 x $2 + 4,000 x $0.10 + 1,000 x $10, for each million: $0.0304.
    # Sonnet 5: 12,000 x $2 + 4,000 x $0.20 + 20,000 x $10, for each million: $0.2248.
    assert line.cost == Decimal("0.2552")
    assert (line.request_id, line.stop_reason) == ("req_1", "end_turn")


async def test_a_reply_that_a_fallback_served_keeps_the_refusal_category(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    # The served reply has no stop details: only its fallback blocks hold the category.
    data = json.loads(fallback_message().to_json())
    uncategorized = data["content"][1] | {"trigger": {"type": "refusal", "category": None}}
    data["content"].insert(1, uncategorized)
    message = BetaMessage.model_validate(data)
    assert (message.stop_reason, message.stop_details) == ("end_turn", None)

    reply = reply_from_message(message, model_asked="claude-sonnet-5-5", request_id=None)
    ai.replies = [reply]
    await give_text(client)

    assert (reply.model, reply.refusal_category) == ("claude-sonnet-5", "cyber")
    [line] = await ledger_lines(empty_database, job="split")
    assert (line.model_served, line.refusal_category) == ("claude-sonnet-5", "cyber")


def test_the_reply_of_a_fallback_joins_its_text_and_keeps_the_fallback_block() -> None:
    reply = reply_from_message(fallback_message(), model_asked="claude-sonnet-5-5", request_id=None)

    assert json.loads(reply.text()) == json.loads(split_json())
    assert [block["type"] for block in reply.content] == ["text", "fallback", "text"]
    assert reply.attempts == [
        Attempt("claude-sonnet-5-5", 10_000, 1_000, 0, 4_000),
        Attempt("claude-sonnet-5", 12_000, 20_000, 0, 4_000),
    ]


def test_a_reply_with_no_attempts_listed_counts_its_top_level_usage() -> None:
    data = json.loads(fallback_message().to_json())
    del data["usage"]["iterations"]
    data |= {"stop_reason": "refusal", "stop_details": {"type": "refusal", "category": "bio"}}
    message = BetaMessage.model_validate(data)

    reply = reply_from_message(message, model_asked="claude-sonnet-5-5", request_id=None)

    assert reply.attempts == [Attempt("claude-sonnet-5", 12_000, 20_000, 0, 4_000)]
    assert (reply.stop_reason, reply.refusal_category) == ("refusal", "bio")


async def test_a_model_with_no_price_counts_at_the_highest_price(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    caplog: pytest.LogCaptureFixture,
) -> None:
    ai.replies = [ai_reply(attempts=[Attempt("claude-new-9", 1_000_000, 100_000, 0, 0)])]

    await give_text(client)

    [line] = await ledger_lines(empty_database, job="split")
    # The highest prices of the list: $10 for each million input tokens, and $50 for output.
    assert line.cost == Decimal(15)
    assert "No price for the model claude-new-9" in caplog.text


async def test_a_call_that_raises_writes_a_line_with_no_tokens(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.replies = [ConnectionError("The network is down.")]

    await give_text(client)

    [line] = await ledger_lines(empty_database, job="split")
    assert (line.stop_reason, line.model_served, line.cost) == ("suro:no_reply", None, 0)
    assert (line.input_tokens, line.output_tokens) == (0, 0)


async def test_a_used_up_budget_makes_no_upload_and_no_ai_call(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    clock: FixedClock,
    storage: LocalStorage,
) -> None:
    clock.time = datetime(2026, 3, 20, tzinfo=UTC)
    await spend(empty_database, "19.99", datetime(2026, 3, 11, tzinfo=UTC))
    await spend(empty_database, "0.01", datetime(2026, 3, 19, tzinfo=UTC))

    response = await client.post("/api/materials/text", json={"text": "Cells."})

    assert response.status_code == 429
    assert "11 April 2026" in response.json()["detail"]
    assert "$" not in response.json()["detail"]
    assert (ai.uploads, ai.requests, storage.folder.exists()) == ([], [], False)


async def test_spending_before_the_11th_does_not_count_and_the_reset_frees_the_budget(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    await spend(empty_database, "20", datetime(2026, 12, 10, 23, 59, tzinfo=UTC))

    clock.time = datetime(2026, 12, 10, 23, 59, 59, tzinfo=UTC)
    used_up = await client.post("/api/materials/text", json={"text": "Cells."})
    clock.time = datetime(2026, 12, 11, tzinfo=UTC)
    after_reset = await client.post("/api/materials/text", json={"text": "Cells."})

    assert used_up.status_code == 429
    assert "11 December 2026" in used_up.json()["detail"]
    assert after_reset.status_code == 202
    assert ai.jobs() == ["reading_check", "split"]


@pytest.mark.parametrize(
    ("model", "dollars"),
    [
        ("claude-opus-4-8", "36.75"),
        ("claude-fable-5-2", "58.20"),
        ("claude-fable-5", "73.50"),
        ("claude-sonnet-4-6", "22.05"),
    ],
)
def test_a_model_that_a_fallback_can_reach_has_its_own_price(model: str, dollars: str) -> None:
    # A million tokens of each kind: input, cache write, cache read, and output.
    assert cost(Attempt(model, 1_000_000, 1_000_000, 1_000_000, 1_000_000)) == Decimal(dollars)


@pytest.mark.parametrize(
    ("attempt", "dollars"),
    [
        (Attempt("claude-sonnet-5-6", 1_000_000, 1_000_000, 1_000_000, 1_000_000), "14.60"),
        (Attempt("claude-haiku-5-5", 100_000, 1_000_000, 0, 0), "0.51"),
        # A longer prompt costs five times as much, and the cached tokens are part of the prompt.
        (Attempt("claude-haiku-5-5", 80_000, 1_000_000, 0, 40_000), "2.542"),
    ],
)
def test_a_model_of_the_judge_test_has_its_own_price(attempt: Attempt, dollars: str) -> None:
    assert cost(attempt) == Decimal(dollars)


async def ask_with_a_failing_database(
    database: Database,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    ai: ScriptedAi,
    failures: int,
    *,
    after_commit: bool = False,
) -> object:
    async with database.transaction() as db:
        learner = (await db.scalars(select(Learner))).one()
    monkeypatch.setattr(saving, "RETRY_WAITS", (0, 0, 0))
    real = database.transaction
    left = [failures]

    @asynccontextmanager
    async def transaction() -> AsyncGenerator[AsyncSession]:
        failing = left[0] > 0
        left[0] -= failing
        if failing and not after_commit:
            raise OSError("The database is gone.")
        async with real() as db:
            yield db
        if failing:
            raise OSError("The connection dropped after the commit.")

    monkeypatch.setattr(database, "transaction", transaction)
    services = OutsideServices(ai=ai, clock=FixedClock(), storage=LocalStorage(tmp_path))
    try:
        return await ask(
            database,
            services,
            split_request(),
            learner_id=learner.id,
            material_id=None,
            after_refusal="offered_try_again",
        )
    finally:
        monkeypatch.setattr(database, "transaction", real)


async def test_the_ledger_tries_again_when_the_database_fails(
    empty_database: Database, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    reply = await ask_with_a_failing_database(
        empty_database, monkeypatch, tmp_path, ScriptedAi(), 3
    )

    assert reply == ai_reply()
    assert len(await ledger_lines(empty_database)) == 1


async def test_a_lost_ledger_line_is_logged_and_the_reply_still_returns(
    empty_database: Database,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    reply = await ask_with_a_failing_database(
        empty_database, monkeypatch, tmp_path, ScriptedAi(), 9
    )

    assert reply == ai_reply()
    assert await ledger_lines(empty_database) == []
    assert "'output_tokens': 1000" in caplog.text
    assert "'cost': Decimal('0.012')" in caplog.text


async def test_a_lost_ledger_line_lets_the_error_of_the_call_go_on(
    empty_database: Database, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    ai = ScriptedAi(ConnectionError("The network is down."))

    with pytest.raises(ConnectionError):
        await ask_with_a_failing_database(empty_database, monkeypatch, tmp_path, ai, 9)


async def test_a_retry_after_a_commit_that_reported_a_failure_writes_one_line(
    empty_database: Database, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    await ask_with_a_failing_database(
        empty_database, monkeypatch, tmp_path, ScriptedAi(), 1, after_commit=True
    )

    assert len(await ledger_lines(empty_database)) == 1
