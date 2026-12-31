"""A split that the model refused or that broke, and the log of a refusal."""

import asyncio
from typing import Any

import httpx
import pytest

from suro.database import Database
from suro.material import material_reading, materials
from suro.material.material_view import STEP_EXPIRY
from suro.models import Material, Objective, Page
from suro.outside import BROKEN_OFF, OutsideServices
from suro.outside.anthropic import reply_from_message
from suro.outside.storage import LocalStorage
from tests.quiz_support import REFUSED
from tests.review_support import material
from tests.support import (
    FixedClock,
    HeldAi,
    Scripted,
    ScriptedAi,
    ai_reply,
    give_pdf,
    give_text,
    ledger_lines,
    off_schema,
    open_client,
    refuse,
    spend,
    split_json,
)
from tests.teaching_support import failing_after_commit, rows, rows_in
from tests.test_spending import fallback_message

SPLIT_AGAIN = "/api/materials/{}/split-again"


async def test_a_refused_split_can_be_tried_again_with_only_the_split_call(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.replies = [REFUSED, ai_reply()]

    material_id = await give_pdf(client)
    refused = await material(client, material_id)
    uploads, asked = len(ai.uploads), len(ai.requests)
    again = await client.post(SPLIT_AGAIN.format(material_id))
    after = await material(client, material_id)

    assert (refused["state"], refused["objectives"]) == ("refused", [])
    assert again.status_code == 202
    assert (after["state"], len(after["objectives"])) == ("ready", 2)
    assert ai.jobs()[asked:] == ["split"]
    assert len(ai.uploads) == uploads
    assert len(await rows(empty_database, Page)) == 3


async def test_a_split_that_is_refused_again_can_be_tried_once_more(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.replies = [REFUSED]
    material_id = await give_text(client)

    await client.post(SPLIT_AGAIN.format(material_id))

    assert (await material(client, material_id))["state"] == "refused"
    assert (await client.post(SPLIT_AGAIN.format(material_id))).status_code == 202
    assert ai.jobs().count("split") == 3


@pytest.mark.parametrize(
    "broken",
    [
        ai_reply("", stop_reason=BROKEN_OFF),
        off_schema(),
        RuntimeError("Something broke."),
        ai_reply("{not json"),
        ai_reply(split_json([])),
    ],
    ids=["broken off", "off schema", "raises", "invalid JSON", "no objectives"],
)
async def test_after_a_first_split_that_breaks_the_learner_can_try_only_the_split_again(
    client: httpx.AsyncClient, ai: ScriptedAi, broken: Scripted
) -> None:
    ai.replies = [broken, ai_reply()]
    material_id = await give_text(client)
    after = await material(client, material_id)

    again = await client.post(SPLIT_AGAIN.format(material_id))

    assert (after["state"], again.status_code) == ("refused", 202)
    assert (await material(client, material_id))["state"] == "ready"
    assert ai.jobs() == ["reading_check", "split", "split"]


async def test_a_server_stop_that_cancels_the_first_split_does_not_pay_for_the_reading_again(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi("split")
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client, asyncio.timeout(10):
        give = asyncio.create_task(give_text(client))
        await held.asked.wait()
        give.cancel()
        with pytest.raises(asyncio.CancelledError):
            await give
        [session] = (await client.get("/api/materials")).json()
        held.release.set()
        again = await client.post(SPLIT_AGAIN.format(session["id"]))
        after = await material(client, session["id"])

    assert (session["state"], again.status_code) == ("refused", 202)
    assert after["state"] == "ready"
    assert held.jobs() == ["reading_check", "split", "split"]


async def test_a_server_stop_during_the_record_of_the_split_does_not_pay_for_the_reading_again(
    client: httpx.AsyncClient, ai: ScriptedAi, monkeypatch: pytest.MonkeyPatch
) -> None:
    recording = asyncio.Event()

    async def never_ends(*_: Any) -> None:
        recording.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(material_reading, "mark_splitting", never_ends)
    async with asyncio.timeout(10):
        give = asyncio.create_task(give_text(client))
        await recording.wait()
        give.cancel()
        with pytest.raises(asyncio.CancelledError):
            await give
        [session] = (await client.get("/api/materials")).json()
        await client.post(SPLIT_AGAIN.format(session["id"]))

    assert (await material(client, session["id"]))["state"] == "ready"
    assert ai.jobs() == ["reading_check", "split"]


@pytest.mark.usefixtures("fast_retries")
async def test_a_split_that_is_not_recorded_and_breaks_does_not_pay_for_the_reading_again(
    client: httpx.AsyncClient, ai: ScriptedAi, monkeypatch: pytest.MonkeyPatch
) -> None:
    ai.replies = [ai_reply("", stop_reason=BROKEN_OFF), ai_reply()]
    monkeypatch.setattr(material_reading, "mark_splitting", refuse)

    material_id = await give_text(client)
    await client.post(SPLIT_AGAIN.format(material_id))

    assert (await material(client, material_id))["state"] == "ready"
    assert ai.jobs() == ["reading_check", "split", "split"]


@pytest.mark.usefixtures("fast_retries")
async def test_a_repeated_end_of_a_broken_first_split_still_offers_only_the_split(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ai.replies = [ai_reply("", stop_reason=BROKEN_OFF)]

    async def ended(real: Any) -> bool:
        return [m.status for m in await rows_in(real, Material)] == ["refused"]

    transaction, reported = failing_after_commit(empty_database, ended)
    monkeypatch.setattr(empty_database, "transaction", transaction)

    material_id = await give_text(client)

    assert reported == [True]
    assert (await material(client, material_id))["state"] == "refused"


async def test_a_split_that_is_saved_stays_when_its_commit_reports_a_failure(
    client: httpx.AsyncClient, empty_database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def saved(real: Any) -> bool:
        return bool(await rows_in(real, Objective))

    transaction, reported = failing_after_commit(empty_database, saved)
    monkeypatch.setattr(empty_database, "transaction", transaction)

    material_id = await give_text(client)
    after = await material(client, material_id)

    assert reported == [True]
    assert (after["state"], len(after["objectives"])) == ("ready", 2)


async def test_a_second_try_of_the_split_that_reaches_the_output_limit_shows_as_too_long(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.replies = [REFUSED, ai_reply(stop_reason="max_tokens")]
    material_id = await give_text(client)

    await client.post(SPLIT_AGAIN.format(material_id))

    assert (await material(client, material_id))["state"] == "too_long"


async def test_a_second_try_of_the_split_that_breaks_does_not_pay_for_the_reading_again(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.replies = [REFUSED, ai_reply("", stop_reason=BROKEN_OFF), ai_reply()]
    material_id = await give_text(client)

    await client.post(SPLIT_AGAIN.format(material_id))
    broken = await material(client, material_id)
    again = await client.post(SPLIT_AGAIN.format(material_id))

    assert (broken["state"], again.status_code) == ("refused", 202)
    assert (await material(client, material_id))["state"] == "ready"
    assert ai.jobs() == ["reading_check", "split", "split", "split"]


async def test_a_server_stop_during_a_second_try_of_the_split_does_not_pay_for_the_reading_again(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    ai.replies = [REFUSED, ai_reply("", stop_reason=BROKEN_OFF), ai_reply()]
    material_id = await give_text(client)

    async def stopped(*_: Any, **__: Any) -> None:
        """A server that stops during the call saves no end of the step."""

    with monkeypatch.context() as patch:
        patch.setattr(materials, "save", stopped)
        await client.post(SPLIT_AGAIN.format(material_id))
    during = await material(client, material_id)
    clock.time += STEP_EXPIRY
    expired = await material(client, material_id)
    again = await client.post(SPLIT_AGAIN.format(material_id))

    assert (during["state"], expired["state"], again.status_code) == ("reading", "refused", 202)
    assert (await material(client, material_id))["state"] == "ready"
    assert ai.jobs() == ["reading_check", "split", "split", "split"]


async def test_the_split_of_a_material_that_was_not_refused_cannot_be_tried_again(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await give_text(client)

    again = await client.post(SPLIT_AGAIN.format(material_id))
    missing = await client.post(SPLIT_AGAIN.format(0))

    assert (again.status_code, missing.status_code) == (409, 404)
    assert ai.jobs().count("split") == 1


async def test_with_no_budget_a_refused_split_is_not_tried_again(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock
) -> None:
    ai.replies = [REFUSED, ai_reply()]
    material_id = await give_text(client)
    await spend(empty_database, "20", clock.now())

    again = await client.post(SPLIT_AGAIN.format(material_id))

    assert again.status_code == 429
    assert (await material(client, material_id))["state"] == "refused"
    assert ai.jobs().count("split") == 1


@pytest.mark.parametrize(
    "reply", [REFUSED, ai_reply("", stop_reason=BROKEN_OFF)], ids=["refused", "broken off"]
)
async def test_a_material_with_no_split_that_the_learner_gives_again_waits_for_their_choice(
    client: httpx.AsyncClient, ai: ScriptedAi, reply: Scripted
) -> None:
    ai.replies = [reply]
    material_id = await give_text(client, "Cells.")

    given = await client.post("/api/materials/text", json={"text": "Cells."})

    assert given.json() == {"id": material_id, "given_before": True}
    assert (await material(client, material_id))["state"] == "refused"
    assert ai.jobs() == ["reading_check", "split"]


async def test_the_log_of_a_refused_split_names_the_model_and_what_followed(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.replies = [REFUSED]
    material_id = await give_text(client)

    [line] = await ledger_lines(empty_database, "split")
    [reading] = await ledger_lines(empty_database, "reading_check")

    assert (line.material_id, line.concept_id, line.request_id) == (
        material_id,
        None,
        "req_scripted",
    )
    assert (line.refused_by, line.refused_in_part, line.refusal_category, line.after_refusal) == (
        ["claude-sonnet-5-5"],
        False,
        "bio",
        "offered_try_again",
    )
    assert (reading.refused_by, reading.refused_in_part, reading.after_refusal) == ([], None, None)


async def test_the_log_holds_a_refusal_after_which_the_fallback_served_the_reply(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.replies = [
        reply_from_message(fallback_message(), model_asked="claude-sonnet-5-5", request_id="req_1")
    ]

    material_id = await give_text(client)

    assert (await material(client, material_id))["state"] == "ready"
    [line] = await ledger_lines(empty_database, "split")
    # Sonnet 5.5 wrote the first 40 characters, and then it refused.
    assert (line.refused_by, line.refused_in_part, line.model_served, line.after_refusal) == (
        ["claude-sonnet-5-5"],
        True,
        "claude-sonnet-5",
        "served_by_fallback",
    )


def test_a_refusal_of_every_model_names_each_one_in_order() -> None:
    message = fallback_message()
    # The fallback refused too, and neither model wrote a text.
    message = message.model_copy(update={"content": message.content[1:2], "stop_reason": "refusal"})

    reply = reply_from_message(message, model_asked="claude-sonnet-5-5", request_id=None)

    assert reply.refused_by == ("claude-sonnet-5-5", "claude-sonnet-5")
    assert reply.refused_in_part is False


async def test_the_log_of_a_split_that_reaches_the_output_limit_names_the_limit(
    client: httpx.AsyncClient, ai: ScriptedAi, caplog: pytest.LogCaptureFixture
) -> None:
    ai.replies = [ai_reply(stop_reason="max_tokens")]

    await give_text(client)

    assert "the split stopped with max_tokens" in caplog.text
