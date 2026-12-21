import asyncio
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import timedelta
from decimal import Decimal
from typing import Any

import httpx
import pytest
from sqlalchemy import update

from suro import doubt_check, doubting
from suro.database import Database
from suro.models import Concept, DoubtCheck, DoubtedStatement, Objective
from suro.outside import BROKEN_OFF, TOO_LONG, Attempt, CancelledWithReply, OutsideServices
from suro.outside.storage import LocalStorage
from tests.support import (
    FixedClock,
    HeldAi,
    ScriptedAi,
    ai_reply,
    check_reply,
    doubts_json,
    give_text,
    ledger_lines,
    open_client,
    refuse,
)
from tests.teaching_support import (
    SPLIT,
    START,
    Transaction,
    check_tasks,
    checks_ended,
    events,
    failing_after_commit,
    ready_material,
    rows,
    rows_in,
    said,
    started,
)


@asynccontextmanager
async def held_client(
    database: Database, clock: FixedClock, storage: LocalStorage
) -> AsyncGenerator[tuple[httpx.AsyncClient, HeldAi]]:
    """A client whose check replies only when the test lets it."""
    held = HeldAi("doubt_check")
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(database, outside) as client:
        yield client, held
        # A test that fails must not leave the check held.
        held.release.set()


async def start(client: httpx.AsyncClient, material_id: int) -> list[dict[str, Any]]:
    """The events of a start. A start that waits for the held check fails, and does not hang."""
    async with asyncio.timeout(5):
        return events(await client.post(START.format(material_id)))


async def test_the_check_and_the_first_tutor_call_both_read_the_tutors_file(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    await started(client, ai)

    assert sorted(ai.jobs()[-2:]) == ["doubt_check", "tutor"]
    [check] = [r for r in ai.requests if r.job == "doubt_check"]
    [first] = [r for r in ai.requests if r.job == "tutor"]
    assert check.messages[0]["content"][0] == first.messages[0]["content"][0]
    # The upload of the material, and one upload of the pages of the objective.
    assert len(ai.uploads) == 2


async def test_the_tutors_first_words_arrive_while_the_check_still_runs_and_it_saves_after(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    async with held_client(empty_database, clock, storage) as (client, held):
        held.scripts["doubt_check"] = [check_reply((2, "Cells make ice."))]
        held.scripts["tutor"] = [said()]
        material_id = await ready_material(client, held)

        shown = await start(client, material_id)

        assert shown[-1]["type"] == "replied"
        assert any(event["type"] == "text" for event in shown)
        assert held.jobs().count("doubt_check") == 1
        assert len(check_tasks()) == 1
        assert await rows(empty_database, DoubtCheck) == []

        held.release.set()
        await checks_ended()

        [record] = await rows(empty_database, DoubtCheck)
        assert record.failure is None
        assert [s.statement for s in await rows(empty_database, DoubtedStatement)] == [
            "Cells make ice."
        ]


async def test_a_failed_first_tutor_call_leaves_the_check_running_until_it_saves_its_record(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    async with held_client(empty_database, clock, storage) as (client, held):
        held.scripts["doubt_check"] = [check_reply((2, "Cells make ice."))]
        held.scripts["tutor"] = [ai_reply("", stop_reason="refusal"), said()]
        material_id = await ready_material(client, held)

        failed = await start(client, material_id)
        assert failed[-1]["type"] == "failed"
        assert len(check_tasks()) == 1

        held.release.set()
        await checks_ended()
        again = await start(client, material_id)
        await checks_ended()

        assert again[-1]["type"] == "replied"
        assert held.jobs().count("doubt_check") == 1
        assert len(await rows(empty_database, DoubtCheck)) == 1
        assert len(await rows(empty_database, DoubtedStatement)) == 1


async def test_a_start_while_the_check_of_its_objective_still_runs_makes_no_second_check(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    async with held_client(empty_database, clock, storage) as (client, held):
        held.scripts["tutor"] = [ai_reply("", stop_reason="refusal"), said()]
        material_id = await ready_material(client, held)

        await start(client, material_id)
        again = await start(client, material_id)

        assert again[-1]["type"] == "replied"
        assert held.jobs().count("doubt_check") == 1
        assert len(check_tasks()) == 1

        held.release.set()
        await checks_ended()

        assert len(await rows(empty_database, DoubtCheck)) == 1


async def test_the_check_request_has_its_settings_the_pages_to_check_and_its_schema(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    await started(client, ai)

    [check] = [r for r in ai.requests if r.job == "doubt_check"]
    assert (check.model, check.effort, check.max_tokens) == ("claude-sonnet-5-5", "high", 16000)
    assert check.system.startswith("You check a study material for Suro")
    _, text = check.messages[0]["content"]
    # The file holds pages 2, 3, and 5. Page 5 is of a concept that the objective builds on.
    assert text["text"].startswith(
        "The attached file holds pages of the material. Page 1 of the file is page 2 of the "
        "material, page 2 of the file is page 3 of the material, page 3 of the file is page 5"
    )
    assert "Check these pages of the material: 2, 3. Any other page" in text["text"]
    assert check.time_limit == timedelta(minutes=10)
    # The tutor's call keeps the limit of every other call.
    [first] = [r for r in ai.requests if r.job == "tutor"]
    assert first.time_limit is None
    assert check.output_schema is not None
    assert check.output_schema["required"] == ["doubted_statements"]


async def test_the_check_of_a_pasted_text_says_that_the_file_is_pasted_text(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.replies = [ai_reply(SPLIT)]
    material_id = await give_text(client, " ".join(f"word{n}" for n in range(500 * 5)))
    ai.scripts["tutor"] = [said()]

    await client.post(START.format(material_id))
    await checks_ended()

    [check] = [r for r in ai.requests if r.job == "doubt_check"]
    assert "The file is pasted text." in check.messages[0]["content"][1]["text"]


async def test_an_objective_with_no_readable_page_of_its_own_gets_no_check(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await ready_material(client, ai)
    # Only page 5 of C5, which the objective builds on, stays.
    async with empty_database.transaction() as db:
        await db.execute(update(Concept).where(Concept.name != "Concept C5").values(pages=[]))
    ai.scripts["tutor"] = [said()]

    started_events = events(await client.post(START.format(material_id)))

    assert started_events[-1]["type"] == "replied"
    assert "doubt_check" not in ai.jobs()
    assert await rows(empty_database, DoubtCheck) == []


async def test_the_doubts_of_the_check_are_saved_with_their_page_material_and_objective(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.scripts["doubt_check"] = [check_reply((2, "Cells make ice."), (3, "Fire is cold."))]

    material_id = await started(client, ai)

    [objective] = [o for o in await rows(empty_database, Objective) if o.position == 0]
    saved = await rows(empty_database, DoubtedStatement)
    assert sorted((s.page, s.statement) for s in saved) == [
        (2, "Cells make ice."),
        (3, "Fire is cold."),
    ]
    assert {(s.material_id, s.objective_id, s.named_by) for s in saved} == {
        (material_id, objective.id, "check")
    }


async def test_a_check_that_gave_its_doubts_is_recorded_as_done_for_its_objective(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.scripts["doubt_check"] = [check_reply((2, "Cells make ice."))]

    await started(client, ai)

    [objective] = [o for o in await rows(empty_database, Objective) if o.position == 0]
    [record] = await rows(empty_database, DoubtCheck)
    assert (record.objective_id, record.failure) == (objective.id, None)


async def test_a_doubt_on_a_page_that_is_not_of_the_objective_is_dropped(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    # Page 5 is in the file, for a concept that the objective builds on. Page 9 is in no file.
    check = check_reply((5, "Built on."), (9, "Nowhere."), (2, "Kept."))
    ai.scripts["doubt_check"] = [check]

    await started(client, ai)

    assert [s.statement for s in await rows(empty_database, DoubtedStatement)] == ["Kept."]


async def test_the_dropped_doubts_are_logged_with_their_count_and_not_their_text(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    caplog: pytest.LogCaptureFixture,
) -> None:
    check = check_reply((5, "Built on."), (9, "Nowhere."), (2, "Kept."))
    ai.scripts["doubt_check"] = [check]

    with caplog.at_level(logging.WARNING, logger=doubting.__name__):
        await started(client, ai)

    [objective] = [o for o in await rows(empty_database, Objective) if o.position == 0]
    [dropped] = [r for r in caplog.records if "not its own" in r.getMessage()]
    assert dropped.levelno == logging.WARNING
    assert dropped.args == (objective.id, 2)
    assert "Built on." not in caplog.text
    assert "Nowhere." not in caplog.text


CHECK_FAILURES = {
    "refused": (ai_reply("", stop_reason="refusal", refusal_category="bio"), "refused"),
    "cut off": (ai_reply(doubts_json((2, "Cells"))[:20], stop_reason="max_tokens"), "cut_off"),
    "too long": (ai_reply("", stop_reason=TOO_LONG), "cut_off"),
    "broken": (ai_reply('{"doubted_statements": [{"page": "two"}]}'), "broken"),
}


@pytest.mark.parametrize(("reply", "failure"), CHECK_FAILURES.values(), ids=CHECK_FAILURES.keys())
async def test_a_check_that_gave_no_doubts_is_recorded_as_failed_and_the_teaching_starts(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, reply: Any, failure: str
) -> None:
    ai.scripts["doubt_check"] = [reply]

    await started(client, ai)

    [record] = await rows(empty_database, DoubtCheck)
    assert record.failure == failure
    assert await rows(empty_database, DoubtedStatement) == []


async def test_a_check_call_that_raised_leaves_no_record_and_the_teaching_starts(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.scripts["doubt_check"] = [ConnectionError("The network is down.")]

    await started(client, ai)

    assert await rows(empty_database, DoubtCheck) == []


async def test_a_check_reply_that_broke_off_leaves_no_record_and_the_teaching_starts(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.scripts["doubt_check"] = [ai_reply("", stop_reason=BROKEN_OFF)]

    await started(client, ai)

    assert await rows(empty_database, DoubtCheck) == []
    assert len(await ledger_lines(empty_database, "doubt_check")) == 1


async def test_a_check_reply_that_code_failed_to_read_does_not_stop_the_teaching(
    client: httpx.AsyncClient, ai: ScriptedAi, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failed(*args: Any) -> Any:
        raise ValueError("An unexpected reply.")

    monkeypatch.setattr(doubt_check, "read", failed)

    await started(client, ai)


async def test_a_cancelled_check_does_not_fail_the_start_writes_its_cost_once_and_saves_no_check(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    # 2,000,000 input tokens at $2 for a million.
    broken = ai_reply(
        "", stop_reason=BROKEN_OFF, attempts=[Attempt("claude-sonnet-5-5", 2_000_000, 0, 0, 0)]
    )
    ai.scripts["doubt_check"] = [CancelledWithReply(broken)]
    ai.scripts["tutor"] = [said()]
    material_id = await ready_material(client, ai)

    shown = events(await client.post(START.format(material_id)))
    await checks_ended()

    assert shown[-1]["type"] == "replied"
    lines = await ledger_lines(empty_database, "doubt_check")
    assert [(line.stop_reason, line.cost) for line in lines] == [(BROKEN_OFF, Decimal(4))]
    assert await rows(empty_database, DoubtCheck) == []


async def test_a_check_that_raised_runs_again_at_the_next_start(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.scripts["doubt_check"] = [ConnectionError("The network is down."), check_reply()]
    ai.scripts["tutor"] = [ai_reply("", stop_reason="refusal"), said()]
    material_id = await ready_material(client, ai)

    failed = events(await client.post(START.format(material_id)))
    await checks_ended()
    again = events(await client.post(START.format(material_id)))
    await checks_ended()

    assert (failed[-1]["type"], again[-1]["type"]) == ("failed", "replied")
    assert ai.jobs().count("doubt_check") == 2
    [record] = await rows(empty_database, DoubtCheck)
    assert record.failure is None


async def test_a_start_again_after_a_failed_tutor_call_makes_no_second_check(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.scripts["doubt_check"] = [check_reply((2, "Cells make ice."))]
    ai.scripts["tutor"] = [ai_reply("", stop_reason="refusal"), said()]
    material_id = await ready_material(client, ai)

    await client.post(START.format(material_id))
    await checks_ended()
    again = events(await client.post(START.format(material_id)))
    await checks_ended()

    assert again[-1]["type"] == "replied"
    assert ai.jobs().count("doubt_check") == 1
    assert len(await rows(empty_database, DoubtedStatement)) == 1


async def test_each_check_call_writes_one_ledger_line_also_one_that_raised(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.scripts["doubt_check"] = [ConnectionError("The network is down."), check_reply()]
    ai.scripts["tutor"] = [ai_reply("", stop_reason="refusal"), said()]
    material_id = await ready_material(client, ai)

    await client.post(START.format(material_id))
    await checks_ended()
    await client.post(START.format(material_id))
    await checks_ended()

    lines = await ledger_lines(empty_database, "doubt_check")
    assert [(line.material_id, line.effort) for line in lines] == [(material_id, "high")] * 2


@pytest.mark.usefixtures("fast_retries")
async def test_a_check_save_that_reported_a_failure_after_its_commit_keeps_the_check_once(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ai.scripts["doubt_check"] = [check_reply((2, "Cells make ice."))]

    async def saved(transaction: Transaction) -> list[DoubtCheck]:
        return await rows_in(transaction, DoubtCheck)

    transaction, reported = failing_after_commit(empty_database, saved)
    monkeypatch.setattr(empty_database, "transaction", transaction)
    await started(client, ai)
    monkeypatch.undo()

    assert reported
    assert len(await rows(empty_database, DoubtCheck)) == 1
    assert len(await rows(empty_database, DoubtedStatement)) == 1


@pytest.mark.usefixtures("fast_retries")
async def test_a_check_that_the_database_never_saves_does_not_stop_the_teaching(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ai.scripts["doubt_check"] = [check_reply((2, "Cells make ice."))]
    real = doubting.statements

    def refused(*args: Any) -> list[DoubtedStatement]:
        if args[2] == "check":
            refuse()
        return real(*args)

    monkeypatch.setattr(doubting, "statements", refused)

    await started(client, ai)

    assert await rows(empty_database, DoubtCheck) == []
