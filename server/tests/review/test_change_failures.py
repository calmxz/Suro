"""A request to change the objectives that fails, is refused, or loses its write."""

import asyncio
from datetime import timedelta
from typing import Any
from unittest.mock import ANY

import httpx
import pytest
from sqlalchemy.exc import DBAPIError

from suro.database import Database
from suro.material import material_view
from suro.material.material_view import STEP_EXPIRY
from suro.models import Concept, Material
from suro.outside import BROKEN_OFF, AiReply, Attempt, CancelledWithReply
from suro.review import changing
from tests.review_support import (
    CHANGE,
    O1,
    O2,
    O3,
    ask_change,
    change_json,
    declined,
    in_review,
    kept,
    material,
    order,
    titles,
)
from tests.support import (
    FixedClock,
    ScriptedAi,
    ai_reply,
    concept,
    ledger_lines,
    off_schema,
    refuse,
    spend,
)
from tests.teaching_support import (
    failing_after_commit,
    lose_the_answer_to_the_next_commit,
    rows,
    rows_in,
    said,
    start_ended,
)

FAILURES = {
    "refusal": (ai_reply(change_json(O1), stop_reason="refusal"), "refused"),
    "max_tokens": (ai_reply(change_json(O1), stop_reason="max_tokens"), "cut_off"),
    "too long": (ai_reply(stop_reason="suro:too_long"), "too_long"),
    "too long for the model": (
        ai_reply(stop_reason="model_context_window_exceeded"),
        "too_long",
    ),
    "broken off": (ai_reply(change_json(O1), stop_reason=BROKEN_OFF), "broken"),
    "off schema": (off_schema(change_json(O1)), "broken"),
    "invalid JSON": (ai_reply("{not json"), "broken"),
    "no objectives": (ai_reply(change_json()), "broken"),
    "no known concept": (ai_reply(change_json(kept("O1", "C99"))), "broken"),
    "no reply": (ConnectionError("The connection broke."), "broken"),
}


@pytest.mark.parametrize(("reply", "state"), FAILURES.values(), ids=FAILURES.keys())
async def test_a_failed_change_keeps_the_objectives_counts_its_cost_once_and_ends_the_step(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    reply: AiReply | BaseException,
    state: str,
) -> None:
    material_id = await in_review(client, ai)
    before = await material(client, material_id)

    shown = await ask_change(client, ai, material_id, reply)

    assert shown["change"] == {"state": state, "message_ids": ANY, "reason": None}
    assert shown["objectives"] == before["objectives"]
    assert len(await ledger_lines(empty_database, "objective_change")) == 1
    again = await ask_change(client, ai, material_id, change_json(O2, O1, O3))
    assert (again["change"]["state"], titles(again)) == ("changed", ["O2", "O1", "O3"])


async def test_a_cancelled_change_keeps_its_cost_and_the_objectives(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai)
    reply = ai_reply(change_json(O1), attempts=[Attempt("claude-sonnet-5-5", 500, 0, 0, 0)])
    ai.scripts["objective_change"] = [CancelledWithReply(reply)]

    with pytest.raises(asyncio.CancelledError):
        await client.post(CHANGE.format(material_id), json={"text": "Change."})

    shown = await material(client, material_id)
    assert (shown["change"]["state"], titles(shown)) == ("broken", ["O1", "O2", "O3"])
    [line] = await ledger_lines(empty_database, "objective_change")
    assert line.input_tokens == 500
    assert (await order(client, material_id, "O3", "O2", "O1")).status_code == 200


@pytest.mark.usefixtures("fast_retries")
async def test_a_change_that_the_database_refuses_once_is_saved_with_one_call(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    material_id = await in_review(client, ai)
    real = changing.save_change
    failures = [refuse]

    async def once(*args: Any) -> None:
        if failures:
            failures.pop()(*args)
        await real(*args)

    monkeypatch.setattr(changing, "save_change", once)

    shown = await ask_change(client, ai, material_id, change_json(O2, O1, O3))

    assert (shown["change"]["state"], titles(shown)) == ("changed", ["O2", "O1", "O3"])
    assert len(await ledger_lines(empty_database, "objective_change")) == 1


@pytest.mark.usefixtures("fast_retries")
async def test_a_change_that_the_database_always_refuses_leaves_the_objectives_and_says_so(
    client: httpx.AsyncClient, ai: ScriptedAi, monkeypatch: pytest.MonkeyPatch
) -> None:
    material_id = await in_review(client, ai)
    monkeypatch.setattr(changing, "save_change", refuse)

    shown = await ask_change(client, ai, material_id, change_json(O2, O1, O3))

    assert (shown["change"]["state"], titles(shown)) == ("broken", ["O1", "O2", "O3"])
    assert (await order(client, material_id, "O3", "O2", "O1")).status_code == 200


@pytest.mark.usefixtures("fast_retries")
async def test_a_commit_that_reports_a_failure_saves_the_change_once(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    material_id = await in_review(client, ai)

    async def saved(transaction: Any) -> bool:
        [row] = await rows_in(transaction, Material)
        return row.change_state == "changed"

    transaction, reported = failing_after_commit(empty_database, saved)
    monkeypatch.setattr(empty_database, "transaction", transaction)

    # A second save would insert the new concept again.
    new = concept("N1") | {"name": "New"}
    reply = change_json(kept("O2", "C3", "N1"), O3, new=(new,))
    shown = await ask_change(client, ai, material_id, reply)

    assert reported == [True]
    assert (shown["change"]["state"], titles(shown)) == ("changed", ["O2", "O3"])
    assert [c.name for c in await rows(empty_database, Concept)].count("New") == 1


async def test_a_request_whose_reply_the_server_cannot_build_holds_no_step(
    client: httpx.AsyncClient, ai: ScriptedAi, monkeypatch: pytest.MonkeyPatch
) -> None:
    material_id = await in_review(client, ai)
    with monkeypatch.context() as broken:
        broken.setattr(material_view, "review_objectives", refuse)
        with pytest.raises(DBAPIError):
            await client.post(CHANGE.format(material_id), json={"text": "Change."})

    shown = await material(client, material_id)

    assert shown["change"] is None
    assert "objective_change" not in ai.jobs()
    assert (await order(client, material_id, "O3", "O2", "O1")).status_code == 200


async def test_a_change_that_a_server_stop_cut_off_ends_as_failed_after_the_step_expires(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await in_review(client, ai)
    async with empty_database.transaction() as db:
        cut_off = await db.get_one(Material, material_id)
        cut_off.change_state, cut_off.step_started_at = "running", clock.now()

    running = await material(client, material_id)
    clock.time += STEP_EXPIRY - timedelta(seconds=1)
    still_running = await material(client, material_id)
    clock.time += timedelta(seconds=1)
    ended = await material(client, material_id)

    assert [m["change"]["state"] for m in (running, still_running, ended)] == [
        "running",
        "running",
        "broken",
    ]


async def test_a_change_with_no_budget_no_text_or_too_long_a_text_makes_no_call(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await in_review(client, ai)
    path = CHANGE.format(material_id)

    empty = await client.post(path, json={"text": "  "})
    too_long = await client.post(path, json={"text": "a" * 5001})
    await spend(empty_database, "20", clock.now())
    used_up = await client.post(path, json={"text": "Change."})

    assert [r.status_code for r in (empty, too_long, used_up)] == [400, 413, 429]
    assert "11 January 2026" in used_up.json()["detail"]
    assert "objective_change" not in ai.jobs()
    assert (await material(client, material_id))["change"] is None


async def test_a_change_after_the_teaching_started_is_refused(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai)
    ai.scripts["tutor"] = [said()]
    await start_ended(client, material_id)

    refused = await client.post(CHANGE.format(material_id), json={"text": "Change."})

    assert refused.status_code == 409
    assert "has started" in refused.json()["detail"]
    assert "objective_change" not in ai.jobs()


async def test_a_nul_a_lone_surrogate_and_a_page_outside_the_material_do_not_lose_a_change(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai)
    new = concept("N1", pages=[1, 2**40]) | {"name": "New\x00", "quote": "Cells \ud800."}

    shown = await ask_change(
        client, ai, material_id, change_json(kept("O1", "C1", "N1"), new=(new,))
    )
    refused = await ask_change(client, ai, material_id, declined("Not\x00 there."))

    assert shown["change"]["state"] == "changed"
    [saved] = [c for c in await rows(empty_database, Concept) if c.name.startswith("New")]
    assert (saved.name, saved.pages) == ("New", [1])
    assert refused["change"] == {"state": "declined", "message_ids": ANY, "reason": "Not there."}


async def test_a_change_whose_saved_claim_reports_a_failure_is_broken_and_the_next_one_runs(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    material_id = await in_review(client, ai)
    lose_the_answer_to_the_next_commit(empty_database, monkeypatch)
    with pytest.raises(OSError, match="got lost"):
        await client.post(CHANGE.format(material_id), json={"text": "Change."})

    shown = await material(client, material_id)
    again = await ask_change(client, ai, material_id, change_json(O2, O1, O3))

    assert shown["change"]["state"] == "broken"
    assert (again["change"]["state"], titles(again)) == ("changed", ["O2", "O1", "O3"])
