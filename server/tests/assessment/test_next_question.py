"""The question that an answer of the final assessment brings: see ADR 0032."""

import json
from datetime import timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import func, select

from suro.assessment import assessment_writing
from suro.assessment.assessment_models import AssessmentAnswer, AssessmentQuestion
from suro.database import Database
from suro.judge import judging
from suro.models import MasteryRecord, Material
from suro.outside import BROKEN_OFF, OutsideServices
from suro.outside.storage import LocalStorage
from tests.assessment_support import (
    answer_on,
    ask_start,
    concepts_asked,
    missed_in,
    once_read,
    quizzed_all,
    reply_to,
    start,
    take_part,
    writer_requests,
    writer_text,
)
from tests.quiz_support import REFUSED, judge_message, judge_requests, judge_tasks, until, view
from tests.quiz_support import judged as judge_says
from tests.refusal_support import again, concept_of
from tests.support import (
    FixedClock,
    HeldAi,
    ScriptedAi,
    ai_reply,
    ledger_lines,
    open_client,
    refuse,
    spend,
)
from tests.teaching_support import failing_after_commit, rows

PROBE = judge_says("probe", "Your answer did not name the city.", hint="Which city?")
# What the call for the one more question on C3 gets of the answer to the first one.
MISSED_ON_C3 = {
    "concept_id": "C1",
    "asks": "use",
    "question": "New use question 1 on C3?",
    "mastery_criterion": "The criterion of use 1 on C3.",
    "reason": "Your answer did not name the city.",
}


async def recorded(database: Database) -> int:
    """How many concepts the final assessment decided."""
    async with database.transaction() as db:
        return await db.scalar(select(func.count(MasteryRecord.assessed_at))) or 0


async def on_c3(client: httpx.AsyncClient, ai: ScriptedAi) -> int:
    """A material whose first objective is done. C3 is open, and C4 comes after it."""
    material_id = await quizzed_all(client, ai)
    await take_part(client, ai, material_id)
    await start(client, material_id)
    return material_id


async def probed(client: httpx.AsyncClient, ai: ScriptedAi, material_id: int) -> dict[str, Any]:
    """C4 gets a move on, and the answer on C3 is on the way. Then the one more question comes."""
    ai.scripts["judge"] = [PROBE]
    await reply_to(client, material_id, "It was in the north.")
    await once_read(client, material_id)
    ai.scripts["judge"] = [judge_says()]
    await reply_to(client, material_id)
    return await once_read(client, material_id)


async def test_the_one_more_question_is_written_after_the_answer_and_asks_for_what_it_missed(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await on_c3(client, ai)
    before = len(writer_requests(ai))

    shown = await probed(client, ai, material_id)

    [request] = writer_requests(ai)[before:]
    text = writer_text(request)
    assert missed_in(request) == [MISSED_ON_C3]
    assert "Never state the missing part in the question" in text
    [asked] = concepts_asked(text)
    assert (asked["name"], asked["questions_to_write"]) == ("Concept C3", ["use"])
    # The reason of the judge goes into the call, and the learner's answer does not.
    assert "It was in the north." not in text
    assert shown["turns"][-1]["text"] == "New use question 2 on C3?"
    assert shown["assessment"]["question"]["because"] == "close"
    # One accepted answer to that question gives mastery, by the criterion of that question.
    assert await recorded(empty_database) == 2
    _, shown = await answer_on(client, ai, material_id, shown)
    assert "The criterion of use 2 on C3." in judge_message(judge_requests(ai)[-1])
    assert concept_of(shown, "C3")["state"] == "explained"


async def test_the_first_call_writes_one_question_of_each_kind_and_names_no_missing_part(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_all(client, ai)

    await start(client, material_id)

    [request] = writer_requests(ai)
    asked = concepts_asked(writer_text(request))
    assert [c["questions_to_write"] for c in asked] == [["use"], ["use", "why"]]
    assert missed_in(request) == []
    assert "on the way" not in writer_text(request)


async def test_a_question_from_before_the_answer_never_comes_after_a_probe(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await on_c3(client, ai)
    # A session from before ADR 0032 has a second question on C3 in reserve.
    async with empty_database.transaction() as db:
        first = (
            await db.scalars(
                select(AssessmentQuestion).where(
                    AssessmentQuestion.question == "New use question 1 on C3?"
                )
            )
        ).one()
        db.add(
            AssessmentQuestion(
                concept_id=first.concept_id,
                asks="use",
                question="The reserve names the city.",
                short_answer="A.",
                mastery_criterion="B.",
                created_at=first.created_at,
            )
        )

    shown = await probed(client, ai, material_id)

    assert shown["turns"][-1]["text"] == "New use question 2 on C3?"
    _, shown = await answer_on(client, ai, material_id, shown)
    assert "The reserve names the city." not in [turn["text"] for turn in shown["turns"]]
    assert shown["assessment"]["complete"] is True


async def test_the_learner_goes_on_while_suro_writes_the_question_and_then_waits_for_it(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    ai = HeldAi("nothing")
    async with open_client(empty_database, OutsideServices(ai, clock, storage)) as client:
        material_id = await on_c3(client, ai)
        ai.job, before = "question_writer", len(writer_requests(ai))
        ai.scripts["judge"] = [PROBE, judge_says()]
        await reply_to(client, material_id)
        await ai.asked.wait()
        during = await view(client, material_id)
        assert during["turns"][-1]["text"] == "New use question 1 on C4?"

        await reply_to(client, material_id)
        await until(lambda: len(judge_tasks()) == 1)
        waiting = (await view(client, material_id))["assessment"]
        refused = await ask_start(client, material_id)
        assert await recorded(empty_database) == 2
        ai.release.set()
        after = await once_read(client, material_id)

    assert (waiting["question"], waiting["reading"], waiting["running"]) == (None, False, True)
    assert waiting["writing_lost_at"] == "2026-01-01T00:25:00Z"
    assert waiting["needs_question"] is False
    # No second call can start meanwhile.
    assert refused.status_code == 409
    assert len(writer_requests(ai)) == before + 1
    assert after["turns"][-1]["text"] == "New use question 2 on C3?"


async def test_a_refused_verdict_brings_a_new_question_with_no_missing_part(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await on_c3(client, ai)
    ai.scripts["judge"] = [REFUSED]
    await reply_to(client, material_id)
    await once_read(client, material_id)
    assert missed_in(writer_requests(ai)[-1]) == []
    ai.scripts["judge"] = [judge_says()]
    await reply_to(client, material_id)

    shown = await once_read(client, material_id)

    assert shown["turns"][-1]["text"] == "New use question 2 on C3?"
    assert shown["assessment"]["question"]["because"] == "not_checked"


async def test_a_refused_verdict_on_the_one_more_question_keeps_the_missing_part(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await on_c3(client, ai)
    await probed(client, ai, material_id)
    ai.scripts["judge"] = [REFUSED]
    await reply_to(client, material_id)

    shown = await once_read(client, material_id)

    assert shown["turns"][-1]["text"] == "New use question 3 on C3?"
    assert missed_in(writer_requests(ai)[-1]) == [MISSED_ON_C3]


@pytest.mark.parametrize(
    "reply",
    [
        ai_reply("", stop_reason=BROKEN_OFF),
        ai_reply("{}", stop_reason="max_tokens"),
        ai_reply("not JSON"),
        ai_reply(json.dumps({"questions": []})),
        ConnectionError("Anthropic does not answer."),
    ],
    ids=["broken off", "cut off", "not JSON", "no question", "no connection"],
)
async def test_after_a_failed_call_the_concept_stays_open_and_the_learner_can_ask_for_the_question(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, reply: Any
) -> None:
    material_id = await on_c3(client, ai)
    works = ai.scripts["question_writer"]
    ai.scripts["question_writer"] = [reply]
    lines = len(await ledger_lines(empty_database, "question_writer"))

    shown = (await probed(client, ai, material_id))["assessment"]

    assert (shown["running"], shown["question"], shown["needs_question"]) == (True, None, True)
    # C1 and C2 only: nothing gives mastery without the missing part.
    assert await recorded(empty_database) == 2
    assert len(await ledger_lines(empty_database, "question_writer")) == lines + 1

    ai.scripts["question_writer"] = works
    after = await start(client, material_id)
    assert after["turns"][-1]["text"] == "New use question 2 on C3?"
    assert missed_in(writer_requests(ai)[-1]) == [MISSED_ON_C3]


async def test_a_refused_call_makes_the_concept_unavailable_and_try_again_asks_for_the_missing_part(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await on_c3(client, ai)
    works = ai.scripts["question_writer"]
    ai.scripts["question_writer"] = [REFUSED]

    shown = await probed(client, ai, material_id)

    assert (concept_of(shown, "C3")["state"], shown["state"]) == ("unavailable", "results")
    line = (await ledger_lines(empty_database, "question_writer"))[-1]
    assert (line.after_refusal, line.concept_id) == (
        "concept_unavailable",
        concept_of(shown, "C3")["id"],
    )

    ai.scripts["question_writer"] = works
    [event] = await again(client, material_id, "C3")
    assert event["teaching"]["turns"][-1]["text"] == "New use question 2 on C3?"
    assert missed_in(writer_requests(ai)[-1]) == [MISSED_ON_C3]


async def test_a_lost_call_gives_the_learner_the_question_after_its_time_and_never_a_second_one(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    ai = HeldAi("nothing")
    async with open_client(empty_database, OutsideServices(ai, clock, storage)) as client:
        material_id = await on_c3(client, ai)
        ai.job = "question_writer"
        ai.scripts["judge"] = [PROBE, judge_says()]
        await reply_to(client, material_id)
        await ai.asked.wait()
        await reply_to(client, material_id)
        await until(lambda: len(judge_tasks()) == 1)
        clock.time += judging.STUCK_AFTER
        lost = (await view(client, material_id))["assessment"]
        ai.job = "nothing"
        shown = await start(client, material_id)
        # The lost call ends after all.
        ai.release.set()
        await until(lambda: not judge_tasks())
        after = await view(client, material_id)

    assert (lost["writing_lost_at"], lost["needs_question"]) == (None, True)
    assert after["turns"] == shown["turns"]
    questions = [q.question for q in await rows(empty_database, AssessmentQuestion)]
    assert questions.count("New use question 2 on C3?") == 1


async def test_a_reteach_on_the_other_question_decides_and_the_late_question_never_shows(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    ai = HeldAi("nothing")
    async with open_client(empty_database, OutsideServices(ai, clock, storage)) as client:
        material_id = await quizzed_all(client, ai)
        await start(client, material_id)
        await reply_to(client, material_id)
        await once_read(client, material_id)
        ai.job = "question_writer"
        ai.scripts["judge"] = [PROBE, judge_says("reteach")]
        await reply_to(client, material_id)
        await ai.asked.wait()
        await reply_to(client, material_id)
        await until(lambda: len(judge_tasks()) == 1)
        during = await view(client, material_id)
        ai.release.set()
        await until(lambda: not judge_tasks())
        after = await view(client, material_id)

    assert (concept_of(during, "C2")["state"], during["state"]) == ("not_yet", "results")
    assert after == during


async def test_the_question_does_not_come_when_the_budget_is_used_up_until_the_learner_asks(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await on_c3(client, ai)
    ai.scripts["judge"] = [judge_says()]
    calls = len(writer_requests(ai))
    held = HeldAi("judge")
    held.scripts["judge"] = [PROBE]
    real, ai.next_reply = ai.next_reply, held.next_reply
    await reply_to(client, material_id)
    await held.asked.wait()
    # The last paid call before the verdict uses up the budget.
    await spend(empty_database, "20", clock.time)
    held.release.set()
    await until(lambda: not judge_tasks())
    ai.next_reply = real
    clock.time += timedelta(days=60)
    await reply_to(client, material_id)
    shown = await once_read(client, material_id)

    assert len(writer_requests(ai)) == calls
    assert shown["assessment"]["needs_question"] is True
    assert (await start(client, material_id))["turns"][-1]["text"] == "New use question 2 on C3?"


@pytest.mark.usefixtures("fast_retries")
@pytest.mark.parametrize("saved", ["the verdict", "the question"])
async def test_a_save_that_reported_a_failure_after_its_commit_brings_one_question(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
    saved: str,
) -> None:
    material_id = await on_c3(client, ai)
    calls = len(writer_requests(ai))
    claims = AssessmentAnswer.writing_started_at.is_not(None)
    follows = AssessmentQuestion.follows_id.is_not(None)

    async def is_saved(real: Any) -> bool:
        found = select(AssessmentAnswer).where(claims)
        if saved == "the question":
            found = select(AssessmentQuestion).where(follows)
        async with real() as db:
            return (await db.scalars(found)).first() is not None

    transaction, reported = failing_after_commit(empty_database, is_saved)
    monkeypatch.setattr(empty_database, "transaction", transaction)
    shown = await probed(client, ai, material_id)

    assert reported == [True]
    assert len(writer_requests(ai)) == calls + 1
    assert [turn["text"] for turn in shown["turns"]].count("New use question 2 on C3?") == 1


@pytest.mark.usefixtures("fast_retries")
async def test_a_question_that_the_database_always_refuses_leaves_the_button(
    client: httpx.AsyncClient, ai: ScriptedAi, monkeypatch: pytest.MonkeyPatch
) -> None:
    material_id = await on_c3(client, ai)
    monkeypatch.setattr(assessment_writing, "_row", refuse)
    shown = await probed(client, ai, material_id)
    monkeypatch.undo()

    assert shown["assessment"]["needs_question"] is True
    assert (await start(client, material_id))["turns"][-1]["text"] == "New use question 2 on C3?"


async def test_a_session_can_be_deleted_while_suro_writes_a_question(
    empty_database: Database,
    clock: FixedClock,
    storage: LocalStorage,
    caplog: pytest.LogCaptureFixture,
) -> None:
    ai = HeldAi("nothing")
    async with open_client(empty_database, OutsideServices(ai, clock, storage)) as client:
        material_id = await on_c3(client, ai)
        lines = len(await ledger_lines(empty_database, "question_writer"))
        caplog.clear()
        ai.job = "question_writer"
        ai.scripts["judge"] = [PROBE]
        await reply_to(client, material_id)
        await ai.asked.wait()
        deleted = await client.delete(f"/api/materials/{material_id}")
        ai.release.set()
        await until(lambda: not judge_tasks())

    assert deleted.status_code in (200, 204)
    assert await rows(empty_database, Material) == []
    assert len(await ledger_lines(empty_database, "question_writer")) == lines + 1
    assert [r for r in caplog.records if r.levelname in ("WARNING", "ERROR")] == []
