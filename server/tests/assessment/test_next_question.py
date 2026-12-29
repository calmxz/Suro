"""The question that an answer of the final assessment brings: see ADR 0032."""

import httpx
from sqlalchemy import select

from suro.assessment.assessment_models import AssessmentQuestion
from suro.database import Database
from suro.outside import OutsideServices
from suro.outside.storage import LocalStorage
from tests.assessment_support import (
    MISSED_ON_C3,
    PROBE,
    answer_on,
    ask_start,
    concepts_asked,
    missed_in,
    on_c3,
    once_read,
    probed,
    quizzed_all,
    recorded,
    reply_to,
    start,
    writer_requests,
    writer_text,
)
from tests.quiz_support import REFUSED, judge_message, judge_requests, judge_tasks, until, view
from tests.quiz_support import judged as judge_says
from tests.refusal_support import concept_of
from tests.support import (
    FixedClock,
    HeldAi,
    ScriptedAi,
    open_client,
)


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
    assert "the answer copied the material" in text
    assert (
        "holds each part that the question asks for, and nothing that it does not ask for" in text
    )
    assert "It holds nothing that the learner already showed." in text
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


RULES = [
    "Every number in a question must fit the other numbers",
    "needs no step that neither the pages nor the list",
    "Do not use a case that the material calls unclear or disputed",
    "No question states a rule, a fact, or a result that another question asks for",
]


async def test_the_rules_against_faulty_questions_are_in_each_call_of_the_question_writer(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await on_c3(client, ai)
    await probed(client, ai, material_id)

    first, _, one_more = [writer_text(request) for request in writer_requests(ai)]

    assert ("on the way" in first, "on the way" in one_more) == (False, True)
    for text in (first, one_more):
        assert [rule for rule in RULES if rule not in text] == []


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
