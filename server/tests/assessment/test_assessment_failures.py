"""What can fail in the final assessment: a refusal, a broken call, a repeat, and a save."""

import asyncio
import json
from datetime import timedelta
from typing import Any
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import func, select

from suro.assessment import assessment_writing
from suro.assessment.assessment_models import AssessmentAnswer, AssessmentQuestion
from suro.database import Database
from suro.judge import judging
from suro.models import QuizAnswer
from suro.outside import BROKEN_OFF, OutsideServices
from suro.outside.storage import LocalStorage
from tests.assessment_support import (
    ASSESSMENT_ANSWERS,
    ASSESSMENT_READ_AGAIN,
    O1_ASKS,
    O2_ASKS,
    answer_on,
    ask_start,
    once_read,
    question,
    quizzed_all,
    reply_to,
    start,
    take_part,
    writer_requests,
    written,
)
from tests.quiz_support import (
    READ_AGAIN,
    REFUSED,
    judge_requests,
    judge_tasks,
    judged,
    until,
    view,
)
from tests.refusal_support import again, can_try_again, concept_of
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
from tests.teaching_support import events, failing_after_commit, rows

CUT_OFF = ai_reply("{}", stop_reason="max_tokens")
CONCEPTS = ["C1", "C2", "C3", "C4"]


def states(shown: dict[str, Any]) -> list[str]:
    return [concept_of(shown, name)["state"] for name in CONCEPTS]


async def test_after_a_refused_verdict_a_new_question_comes_and_after_a_second_one_the_concept_is_unavailable(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_all(client, ai)
    await take_part(client, ai, material_id)

    asked, shown = await take_part(client, ai, material_id, REFUSED, "move_on", REFUSED)

    assert asked[-1] == "New use question 2 on C3?"
    assert states(shown) == ["explained", "explained", "unavailable", "explained"]
    result = shown["assessment"]
    # An unavailable concept does not count.
    assert (result["explained"], result["concept_count"], result["complete"]) == (3, 3, True)
    assert result["unavailable"] == ["Concept C3"]


async def test_an_unavailable_concept_gets_a_new_question_at_try_again_and_its_verdict_counts(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await quizzed_all(client, ai)
    await take_part(client, ai, material_id)
    _, before = await take_part(client, ai, material_id, REFUSED, "move_on", REFUSED)
    assert can_try_again(before) == ["C3"]
    one = {"questions": [question("C3", "use", 3, "C1")]}
    ai.scripts["question_writer"] = [ai_reply(json.dumps(one))]

    [event] = await again(client, material_id, "C3")
    asked, shown = await answer_on(client, ai, material_id, event["teaching"], "reteach")

    assert asked == ["New use question 3 on C3?"]
    assert states(shown) == ["explained", "explained", "not_yet", "explained"]
    assert shown["assessment"]["complete"] is False
    line = (await ledger_lines(empty_database, "question_writer"))[-1]
    assert line.concept_id == concept_of(shown, "C3")["id"]


async def test_a_cut_off_verdict_never_makes_a_concept_unavailable(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_all(client, ai)
    await take_part(client, ai, material_id)

    asked, shown = await take_part(client, ai, material_id, CUT_OFF, "move_on", CUT_OFF)

    # The reserve is used up, so Suro writes one more question when the learner asks for it.
    assert len(asked) == 3
    assert shown["assessment"]["needs_question"] is True
    assert shown["state"] == "assessment"
    one = {"questions": [question("C3", "use", 3, "C1")]}
    ai.scripts["question_writer"] = [ai_reply(json.dumps(one))]
    asked, shown = await take_part(client, ai, material_id)
    assert asked == ["New use question 3 on C3?"]
    assert shown["assessment"]["complete"] is True


async def test_a_refused_call_of_the_question_writer_makes_its_concepts_unavailable_and_each_can_be_tried_again(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai)
    clock.time += timedelta(minutes=1)
    ai.scripts["question_writer"] = [REFUSED]

    [failed] = events(await ask_start(client, material_id))

    shown = await view(client, material_id)
    assert failed == {"type": "failed", "detail": assessment_writing.failure_words("refused")}
    assert states(shown) == ["unavailable", "unavailable", "explained", "not_asked"]
    assert can_try_again(shown) == ["C1", "C2"]
    # The refusal does not hold the next objective.
    assert (shown["assessment"]["running"], shown["assessment"]["objective"]) == (
        False,
        "Objective O2",
    )
    [line] = await ledger_lines(empty_database, "question_writer")
    assert (line.stop_reason, line.after_refusal) == ("refusal", "concept_unavailable")

    ai.scripts["question_writer"] = [written({"C2": ["use", "why"]}), written(O2_ASKS)]
    [event] = await again(client, material_id, "C2")
    asked, shown = await answer_on(client, ai, material_id, event["teaching"])

    assert asked == ["New use question 1 on C2?", "New why question 1 on C2?"]
    assert states(shown)[:2] == ["unavailable", "explained"]


@pytest.mark.parametrize(
    "reply",
    [
        ai_reply("", stop_reason=BROKEN_OFF),
        CUT_OFF,
        ai_reply("not JSON"),
        ai_reply(json.dumps({"questions": []})),
        ConnectionError("Anthropic does not answer."),
    ],
    ids=["broken off", "cut off", "not JSON", "no question", "no connection"],
)
async def test_a_failed_call_of_the_question_writer_saves_nothing_and_can_be_tried_again(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, reply: Any
) -> None:
    material_id = await quizzed_all(client, ai)
    before = (await view(client, material_id))["assessment"]
    ai.scripts["question_writer"] = [reply]

    [failed] = events(await ask_start(client, material_id))

    assert failed["type"] == "failed"
    assert (await view(client, material_id))["assessment"] == before
    assert await rows(empty_database, AssessmentQuestion) == []
    assert len(await ledger_lines(empty_database, "question_writer")) == 1
    ai.scripts["question_writer"] = [written(O1_ASKS)]
    assert (await start(client, material_id))["assessment"]["running"] is True


async def test_a_reply_with_unusable_questions_keeps_the_rest_and_suro_writes_the_missing_one_later(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_all(client, ai)
    await take_part(client, ai, material_id)
    questions = [
        question("C3", "use", 1, "C1"),
        # A quiz question again, in other letters and spaces.
        question("C4", "use", 1, "C2", question="question 1  ON c3?"),
        question("C4", "use", 1, "C2", mastery_criterion=" "),
        question("C4", "use", 1, "C9"),
        {"concept_id": "C2"},
    ]
    ai.scripts["question_writer"] = [
        ai_reply(json.dumps({"questions": questions})),
        written({"C4": ["use"]}),
    ]

    asked, shown = await take_part(client, ai, material_id)
    assert asked == ["New use question 1 on C3?"]
    assert shown["assessment"]["needs_question"] is True

    asked, shown = await take_part(client, ai, material_id)
    assert asked == ["New use question 1 on C4?"]
    assert shown["assessment"]["complete"] is True


async def test_a_broken_judge_call_holds_the_results_until_it_is_read_again(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_all(client, ai)
    await take_part(client, ai, material_id)
    broken = ai_reply("", stop_reason=BROKEN_OFF)

    _, shown = await take_part(client, ai, material_id, broken, "move_on")
    assert (shown["assessment"]["running"], shown["assessment"]["unread"]) == (True, 1)
    assert shown["assessment"]["needs_question"] is False

    ai.scripts["judge"] = [judged()]
    url = ASSESSMENT_READ_AGAIN.format(material_id)
    assert (await client.post(url)).status_code == 200
    shown = await once_read(client, material_id)
    assert shown["assessment"]["complete"] is True
    assert (await client.post(url)).status_code == 409


async def test_a_lost_judge_call_can_be_read_again_after_its_time(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    ai = HeldAi("nothing")
    outside = OutsideServices(ai=ai, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await quizzed_all(client, ai)
        await start(client, material_id)
        before = len(judge_requests(ai))
        ai.job = "judge"
        await reply_to(client, material_id)
        during = (await view(client, material_id))["assessment"]
        clock.time += judging.STUCK_AFTER
        after = (await view(client, material_id))["assessment"]
        ai.job = "nothing"
        ai.scripts["judge"] = [judged()]
        url = ASSESSMENT_READ_AGAIN.format(material_id)
        replies = await asyncio.gather(*(client.post(url) for _ in range(2)))
        read = (await once_read(client, material_id))["assessment"]
        calls = len(judge_requests(ai))
        ai.release.set()

    assert (during["reading"], during["unread"]) == (True, 0)
    assert during["read_again_at"] == "2026-01-01T00:25:00Z"
    assert (after["reading"], after["unread"]) == (False, 1)
    # The lost call, and one more for two requests at once.
    assert sorted(r.status_code for r in replies) == [200, 409]
    assert (calls, read["unread"]) == (before + 2, 0)


async def test_a_verdict_that_brings_a_question_leaves_the_open_question_in_place(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    ai = HeldAi("nothing")
    outside = OutsideServices(ai=ai, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await quizzed_all(client, ai)
        await take_part(client, ai, material_id)
        await start(client, material_id)
        # The judge reads both answers for a while. C4 brings its question first.
        ai.scripts["judge"] = [judged("probe", "R.", hint="H."), judged("probe", "R.", hint="H.")]
        await reply_to(client, material_id)
        await once_read(client, material_id)
        ai.job = "judge"
        await reply_to(client, material_id)
        opened = await view(client, material_id)
        ai.release.set()
        after = await once_read(client, material_id)

    # C3 came first, and the probe on C4 did not take its place.
    assert opened["turns"][-1]["text"] == "New use question 2 on C3?"
    assert after["assessment"]["question"] == opened["assessment"]["question"]
    assert after["assessment"]["question"]["because"] == "close"


async def test_two_starts_at_once_make_one_call(client: httpx.AsyncClient, ai: ScriptedAi) -> None:
    material_id = await quizzed_all(client, ai)

    replies = await asyncio.gather(*(ask_start(client, material_id) for _ in range(2)))

    assert sorted(r.status_code for r in replies) == [200, 409]
    assert len(writer_requests(ai)) == 1


async def test_a_start_and_an_answer_that_arrive_again_are_paid_once(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await quizzed_all(client, ai)
    ids = [{"Message-Id": str(uuid4())} for _ in range(2)]
    first = events(await ask_start(client, material_id, headers=ids[0]))
    assert events(await ask_start(client, material_id, headers=ids[0])) == first
    judge_calls = len(judge_requests(ai))
    body = {"question_id": first[-1]["teaching"]["assessment"]["question"]["id"], "text": "Mine."}

    for _ in range(2):
        url = ASSESSMENT_ANSWERS.format(material_id)
        assert (await client.post(url, json=body, headers=ids[1])).status_code == 200
        await once_read(client, material_id)

    assert len(writer_requests(ai)) == 1
    assert len(judge_requests(ai)) == judge_calls + 1
    assert len(await rows(empty_database, AssessmentAnswer)) == 1


async def test_two_answers_at_once_save_one_and_make_one_judge_call(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await quizzed_all(client, ai)
    shown = await start(client, material_id)
    before = len(judge_requests(ai))
    body = {"question_id": shown["assessment"]["question"]["id"], "text": "Mine."}
    url = ASSESSMENT_ANSWERS.format(material_id)

    replies = await asyncio.gather(*(client.post(url, json=body) for _ in range(2)))
    await once_read(client, material_id)

    assert sorted(r.status_code for r in replies) == [200, 409]
    assert len(await rows(empty_database, AssessmentAnswer)) == 1
    assert len(judge_requests(ai)) == before + 1


@pytest.mark.usefixtures("fast_retries")
async def test_questions_whose_save_reported_a_failure_after_its_commit_are_saved_once(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    material_id = await quizzed_all(client, ai)

    async def saved(real: Any) -> bool:
        async with real() as db:
            return bool(await db.scalar(select(func.count(AssessmentQuestion.id))))

    transaction, reported = failing_after_commit(empty_database, saved)
    monkeypatch.setattr(empty_database, "transaction", transaction)
    shown = await start(client, material_id)
    monkeypatch.undo()

    assert reported == [True]
    assert len(await rows(empty_database, AssessmentQuestion)) == 6
    texts = [turn["text"] for turn in shown["turns"]]
    assert texts.count("New use question 1 on C1?") == 1


@pytest.mark.usefixtures("fast_retries")
async def test_questions_that_the_database_always_refuses_say_so_and_leave_the_start(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    material_id = await quizzed_all(client, ai)
    monkeypatch.setattr(assessment_writing, "go_on", refuse)
    [failed] = events(await ask_start(client, material_id))
    monkeypatch.undo()

    assert failed == {"type": "failed", "detail": assessment_writing.failure_words("broken")}
    assert await rows(empty_database, AssessmentQuestion) == []
    assert len(await ledger_lines(empty_database, "question_writer")) == 1
    assert (await view(client, material_id))["assessment"]["started"] is False


@pytest.mark.usefixtures("fast_retries")
async def test_a_verdict_that_the_database_always_refuses_leaves_the_answer_to_read_again(
    client: httpx.AsyncClient, ai: ScriptedAi, monkeypatch: pytest.MonkeyPatch
) -> None:
    material_id = await quizzed_all(client, ai)
    await start(client, material_id)
    real = judging.save_result

    def save_result(answer: Any, claim: Any, result: Any, now: Any) -> bool:
        if not isinstance(result, str):
            refuse()
        return real(answer, claim, result, now)

    monkeypatch.setattr("suro.assessment.assessment_judging.save_result", save_result)
    await reply_to(client, material_id)
    shown = await once_read(client, material_id)

    assert shown["assessment"]["unread"] == 1


async def test_a_late_verdict_of_a_quiz_does_not_change_what_the_final_assessment_decided(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    ai = HeldAi("nothing")
    async with open_client(empty_database, OutsideServices(ai, clock, storage)) as client:
        # The judge call of the first quiz answer, on C1, broke off.
        broken = ai_reply("", stop_reason=BROKEN_OFF)
        material_id = await quizzed_all(client, ai, broken)
        clock.time += timedelta(minutes=1)
        shown = await start(client, material_id)
        # The learner has it read again, and the judge needs longer than the final assessment.
        ai.job = "judge"
        ai.scripts["judge"] = [judged()]
        assert (await client.post(READ_AGAIN.format(material_id))).status_code == 200
        await ai.asked.wait()
        ai.job = "nothing"
        _, before = await answer_on(client, ai, material_id, shown, "reteach")

        ai.release.set()
        await until(lambda: not judge_tasks())
        shown = await view(client, material_id)

    saved = (await rows(empty_database, QuizAnswer))[0]
    assert saved.verdict == "move_on"
    was, now = concept_of(before, "C1"), concept_of(shown, "C1")
    assert (now["state"], now["reason"]) == (was["state"], was["reason"])
    assert (now["state"], now["reason"]) == ("not_yet", "Hint: reteach.")


async def test_an_answer_or_a_start_over_the_budget_is_refused_and_pays_nothing(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai)
    await start(client, material_id)
    await spend(empty_database, "20", clock.time)
    asked = len(ai.requests)
    refused = await reply_to(client, material_id)
    clock.time += timedelta(days=60)
    for _ in range(3):
        await reply_to(client, material_id)
        await once_read(client, material_id)
    await spend(empty_database, "20", clock.time)
    paid = len(ai.requests)

    not_started = await ask_start(client, material_id)

    assert (refused.status_code, not_started.status_code) == (429, 429)
    assert paid == asked + 3
    assert len(ai.requests) == paid
