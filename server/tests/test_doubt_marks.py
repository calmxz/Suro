import json
from typing import Any

import httpx
import pytest
from sqlalchemy import select

from suro import tutor
from suro.database import Database
from suro.models import DoubtedStatement, Objective, TutorConversation
from suro.outside import OutsideServices
from suro.outside.storage import LocalStorage
from suro.tutor import TutorForm
from tests.quiz_support import mastery_records
from tests.support import FixedClock, ScriptedAi, ai_reply, check_reply, open_client
from tests.teaching_support import (
    START,
    TEACHING,
    Transaction,
    events,
    failing_after_commit,
    ready_material,
    rows,
    said,
    saved_turns,
    send,
    started,
    tutor_requests,
)

MARK = (2, "Cells make ice.")


async def marks(database: Database) -> list[tuple[int, str]]:
    return await marks_in(database.transaction)


async def marks_in(transaction: Transaction) -> list[tuple[int, str]]:
    async with transaction() as db:
        saved = (await db.scalars(select(DoubtedStatement).order_by(DoubtedStatement.id))).all()
    assert {s.named_by for s in saved} <= {"tutor"}
    return [(s.page, s.statement) for s in saved]


async def test_a_mark_of_the_first_reply_is_saved_with_its_material_and_objective(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [said(doubts=(MARK,))]

    material_id = await started(client, ai)

    async with empty_database.transaction() as db:
        [saved] = (await db.scalars(select(DoubtedStatement))).all()
        objective = await db.get_one(Objective, saved.objective_id)
    assert (saved.page, saved.statement, saved.named_by) == (*MARK, "tutor")
    assert (saved.material_id, objective.material_id, objective.position) == (
        material_id,
        material_id,
        0,
    )


async def test_a_mark_of_an_answer_reply_is_saved(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [said(), said("Good.", doubts=((3, "Fire is cold."),))]
    material_id = await started(client, ai)

    await send(client, material_id, "Energy.")

    assert await marks(empty_database) == [(3, "Fire is cold.")]


async def test_the_marks_of_both_calls_of_the_two_call_form_are_saved(
    empty_database: Database, ai: ScriptedAi, clock: FixedClock, storage: LocalStorage
) -> None:
    ai.scripts["tutor"] = [said()]
    ai.scripts["tutor_rating"] = [said("", rating="weak", asks=False, doubts=(MARK,))]
    ai.scripts["tutor_move"] = [said("Again, in another way.", doubts=((3, "Fire is cold."),))]
    outside = OutsideServices(ai=ai, clock=clock, storage=storage)
    async with open_client(empty_database, outside, TutorForm(two_calls=True)) as client:
        material_id = await started(client, ai)
        await send(client, material_id, "A weak answer.")

    assert await marks(empty_database) == [MARK, (3, "Fire is cold.")]


@pytest.mark.usefixtures("fast_retries")
async def test_a_retried_save_of_a_reply_keeps_its_marks_once(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ai.scripts["tutor"] = [said(), said("Next.", doubts=(MARK,))]
    material_id = await started(client, ai)
    transaction, reported = failing_after_commit(empty_database, marks_in)
    monkeypatch.setattr(empty_database, "transaction", transaction)
    replied = await send(client, material_id, "Energy.")
    monkeypatch.undo()

    assert reported
    assert replied[-1]["type"] == "replied"
    assert await marks(empty_database) == [MARK]


async def test_a_mark_with_a_page_that_the_database_cannot_hold_is_dropped_and_the_reply_saved(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [said(doubts=((2**40, "Too far."), MARK))]
    material_id = await ready_material(client, ai)

    started_events = events(await client.post(START.format(material_id)))

    assert await marks(empty_database) == [MARK]
    assert started_events[-1]["type"] == "replied"
    assert len(await saved_turns(empty_database)) == 2


async def test_a_malformed_mark_is_dropped_and_the_reply_saved(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    reply = {"message": "First.", "rating": "none", "asks_practice_question": True}
    doubts = [{"page": 3}, {"page": MARK[0], "statement": MARK[1]}]
    ai.scripts["tutor"] = [ai_reply(json.dumps({**reply, "doubted_statements": doubts}))]
    material_id = await ready_material(client, ai)

    started_events = events(await client.post(START.format(material_id)))

    assert started_events[-1]["type"] == "replied"
    assert len(await saved_turns(empty_database)) == 2
    assert await marks(empty_database) == [MARK]


async def test_a_conversation_from_before_the_field_still_parses_its_replies(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    old_schema = json.loads(json.dumps(tutor.SCHEMA))
    del old_schema["properties"]["doubted_statements"]
    old_schema["required"].remove("doubted_statements")
    monkeypatch.setattr(tutor, "SCHEMA", old_schema)
    old = {"rating": "none", "asks_practice_question": True}
    ai.scripts["tutor"] = [
        ai_reply(json.dumps({"message": "First.", **old})),
        ai_reply(json.dumps({"message": "Second.", **old})),
    ]
    material_id = await started(client, ai)
    monkeypatch.undo()

    replied = await send(client, material_id, "Energy.")

    assert replied[-1]["message"] == "Second."
    assert tutor_requests(ai)[1].output_schema == old_schema
    assert await marks(empty_database) == []


async def run_a_teaching(client: httpx.AsyncClient, ai: ScriptedAi, *, doubts: bool) -> Any:
    """Starts a material, answers once, and returns what the learner saw."""
    found = (MARK,) if doubts else ()
    ai.scripts["doubt_check"] = [check_reply(*found)]
    ai.scripts["tutor"] = [said("First.", doubts=found), said("Next.", "strong", doubts=found)]
    material_id = await ready_material(client, ai)
    started_events = events(await client.post(START.format(material_id)))
    answered = await send(client, material_id, "A strong answer.")
    shown = (await client.get(TEACHING.format(material_id))).json()
    # Each material has its own concepts.
    for objective in shown["objectives"]:
        for concept in objective["concepts"]:
            del concept["id"]
    return started_events, answered, shown


async def test_the_learner_sees_the_same_with_and_without_doubts(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    without = await run_a_teaching(client, ai, doubts=False)
    with_doubts = await run_a_teaching(client, ai, doubts=True)

    assert with_doubts == without
    # The second teaching had doubts.
    assert len(await rows(empty_database, DoubtedStatement)) == 3


async def test_doubts_change_neither_the_progress_of_the_teaching_nor_the_mastery(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    await run_a_teaching(client, ai, doubts=False)
    await run_a_teaching(client, ai, doubts=True)

    async with empty_database.transaction() as db:
        records = (await db.scalars(select(TutorConversation).order_by(TutorConversation.id))).all()
    assert await mastery_records(empty_database) == []
    assert len({(c.concept_position, c.strong_in_row, c.state) for c in records}) == 1
    # The second teaching had doubts.
    assert len(await rows(empty_database, DoubtedStatement)) == 3
