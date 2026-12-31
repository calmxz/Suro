"""What can fail while Suro writes the question that an answer brings: see ADR 0032."""

import asyncio
import json
from datetime import timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import select

from suro.assessment import assessment_writing
from suro.assessment.assessment_models import AssessmentAnswer, AssessmentQuestion
from suro.database import Database
from suro.judge import judging
from suro.models import Material, TutorConversation
from suro.outside import BROKEN_OFF, OutsideServices
from suro.outside.storage import LocalStorage
from tests.assessment_support import (
    MISSED_ON_C3,
    PROBE,
    SPLIT,
    missed_in,
    on_c3,
    once_read,
    probed,
    quizzed_all,
    recorded,
    reply_to,
    start,
    write_asked,
    writer_requests,
    written,
)
from tests.objective_support import know, take_quiz
from tests.quiz_support import REFUSED, judge_tasks, until, view
from tests.quiz_support import judged as judge_says
from tests.refusal_support import again, concept_of
from tests.review_support import in_review
from tests.support import (
    FixedClock,
    HeldAi,
    ScriptedAi,
    ai_reply,
    checks_ended,
    ledger_lines,
    off_schema,
    open_client,
    refuse,
    spend,
)
from tests.teaching_support import START, events, failing_after_commit, rows, said


@pytest.mark.parametrize(
    "reply",
    [
        ai_reply("", stop_reason=BROKEN_OFF),
        off_schema(written({"C3": ["use"]}, 3).text()),
        ai_reply("{}", stop_reason="max_tokens"),
        ai_reply("not JSON"),
        ai_reply(json.dumps({"questions": []})),
        ConnectionError("Anthropic does not answer."),
    ],
    ids=["broken off", "off schema", "cut off", "not JSON", "no question", "no connection"],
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


@pytest.mark.parametrize("late", ["a question", "a refusal"])
async def test_a_reteach_on_the_other_question_decides_and_a_late_reply_changes_nothing(
    empty_database: Database, clock: FixedClock, storage: LocalStorage, late: str
) -> None:
    ai = HeldAi("nothing")
    async with open_client(empty_database, OutsideServices(ai, clock, storage)) as client:
        material_id = await quizzed_all(client, ai)
        await start(client, material_id)
        await reply_to(client, material_id)
        await once_read(client, material_id)
        ai.job = "question_writer"
        if late == "a refusal":
            ai.scripts["question_writer"] = [REFUSED]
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
    saved = [q.question for q in await rows(empty_database, AssessmentQuestion)]
    assert "New use question 2 on C2?" not in saved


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
        # A view that the test reads at the same moment must not get the failure.
        if asyncio.current_task() not in judge_tasks():
            return False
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


async def test_the_one_more_question_shows_also_after_a_failed_first_start(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai, SPLIT)
    ai.scripts["tutor"] = [ConnectionError("Anthropic does not answer.")]
    assert events(await client.post(START.format(material_id)))[-1]["type"] == "failed"
    await checks_ended()
    ai.scripts["tutor"] = [said()]
    ai.scripts["judge"] = [judge_says()]
    ai.scripts["question_writer"] = [write_asked]
    for title in ("O2", "O1"):
        assert (await know(client, material_id, title)).status_code == 200
        await take_quiz(client, material_id)
    # The failed start of O1 left a conversation beside the one that ran.
    assert len(await rows(empty_database, TutorConversation)) == 3

    # The last of the three answers on O1 is on the way.
    await start(client, material_id)
    for verdict in (judge_says(), judge_says(), PROBE):
        ai.scripts["judge"] = [verdict]
        await reply_to(client, material_id)
        shown = await once_read(client, material_id)

    assert shown["turns"][-1]["text"] == "New why question 2 on C2?"
    assert shown["assessment"]["question"]["because"] == "close"


async def test_a_late_save_beside_the_button_never_makes_a_second_question_or_a_failure(
    empty_database: Database,
    clock: FixedClock,
    storage: LocalStorage,
    monkeypatch: pytest.MonkeyPatch,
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
        ai.job = "nothing"
        real = assessment_writing._needed

        async def beside_the_late_save(*args: Any) -> assessment_writing.Needed:
            # The step has read the questions, and its transaction is open. The late save waits.
            ai.release.set()
            await asyncio.sleep(0.3)
            return await real(*args)

        monkeypatch.setattr(assessment_writing, "_needed", beside_the_late_save)
        shown = await start(client, material_id)
        await until(lambda: not judge_tasks())

    assert shown["turns"][-1]["text"] == "New use question 2 on C3?"
    asked = [q.question for q in await rows(empty_database, AssessmentQuestion)]
    assert len([text for text in asked if "C3" in text]) == 2


@pytest.mark.usefixtures("fast_retries")
async def test_a_refusal_that_the_database_did_not_save_at_first_makes_the_concept_unavailable(
    client: httpx.AsyncClient, ai: ScriptedAi, monkeypatch: pytest.MonkeyPatch
) -> None:
    material_id = await on_c3(client, ai)
    ai.scripts["question_writer"] = [REFUSED]
    real = judging.make_unavailable
    fails = [refuse] * 4  # Each try of one save.

    async def make_unavailable(*args: Any, **kw: Any) -> None:
        if fails:
            fails.pop()()
        await real(*args, **kw)

    monkeypatch.setattr(assessment_writing, "make_unavailable", make_unavailable)
    shown = await probed(client, ai, material_id)

    # The first save used up its tries, and the database works again after that.
    assert fails == []
    assert (shown["assessment"]["needs_question"], concept_of(shown, "C3")["state"]) == (
        False,
        "unavailable",
    )
