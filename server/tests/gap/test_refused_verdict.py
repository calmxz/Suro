"""After an answer that the judge refused or cut off, the learner gets a new question."""

import asyncio

import httpx
import pytest
from sqlalchemy import select

from suro.database import Database
from suro.gap import gap
from suro.gap.gap_models import TryQuestion
from suro.material.split import CRITERION_RULE
from suro.models import QuizAnswer
from suro.outside import BROKEN_OFF, AiReply, OutsideServices
from suro.outside.storage import LocalStorage
from tests.gap_support import (
    TRY_QUESTION,
    answer_try,
    at_try_question,
    explain,
    later,
    quizzed,
    tried,
    work,
)
from tests.quiz_support import (
    REFUSED,
    judge_message,
    judge_requests,
    judged,
    mastery_records,
    settled,
    view,
)
from tests.refusal_support import again, ask_again, can_try_again, concept_of
from tests.support import FixedClock, HeldAi, ScriptedAi, ai_reply, ledger_lines, open_client
from tests.teaching_support import note_of, rows, tutor_requests

CUT_OFF = judged(stop_reason="max_tokens")
# C1 has one quiz question, and C2 to C4 have two each.
C1_REFUSED = [REFUSED, *[judged()] * 6]


async def with_new_question(
    client: httpx.AsyncClient, ai: ScriptedAi, verdicts: list[AiReply] | None = None
) -> int:
    """A material whose learner has the new question after C1's answer in the quiz was refused."""
    material_id = await quizzed(client, ai, verdicts or C1_REFUSED)
    ai.scripts["tutor"] = [tried("Suro could not check your answer.")]
    assert (await again(client, material_id, "C1"))[-1]["type"] == "replied"
    return material_id


@pytest.mark.parametrize("failed", [REFUSED, CUT_OFF], ids=["refused", "cut off"])
async def test_after_a_verdict_that_failed_the_tutor_writes_a_new_question_for_the_same_try(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, failed: AiReply
) -> None:
    material_id = await quizzed(client, ai, [failed, *[judged()] * 6])
    before = await view(client, material_id)
    ai.scripts["tutor"] = [tried("Suro could not check your answer.")]

    replied = await again(client, material_id, "C1")

    c1 = concept_of(before, "C1")
    assert (c1["state"], c1["unchecked_answers"], c1["tries"]) == ("not_asked", 1, 0)
    assert can_try_again(before) == ["C1"]
    assert before["quiz"]["suggestion"] == {"concept_id": c1["id"], "because": "not_checked"}
    shown = replied[-1]["teaching"]
    assert (shown["state"], shown["gap"]["try_number"]) == ("gap_question", 1)
    assert shown["turns"][-1]["text"] == f"Suro could not check your answer.\n\n{TRY_QUESTION}"
    assert '"Question 1 on C1?"' in note_of(tutor_requests(ai)[-1])

    # Its verdict is that of the first try.
    ai.scripts["judge"] = [judged()]
    await answer_try(client, material_id, "It makes less.")
    after = await settled(client, material_id)
    assert after["state"] == "results"
    c1 = concept_of(after, "C1")
    assert (c1["state"], c1["tries"], c1["unchecked_answers"]) == ("explained", 1, 0)
    assert can_try_again(after) == []
    message = judge_message(judge_requests(ai)[-1])
    assert TRY_QUESTION in message
    assert "This is try 1 of 3" in message
    assert await mastery_records(empty_database) == [("mastery", 1)] * 4


async def test_a_new_question_after_a_verdict_that_failed_gets_the_rule_for_a_criterion(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    await with_new_question(client, ai)

    assert CRITERION_RULE in note_of(tutor_requests(ai)[-1])


async def test_a_new_question_with_no_move_on_goes_back_to_the_results_with_two_tries_left(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await with_new_question(client, ai)
    ai.scripts["judge"] = [judged("probe", "Not yet.", hint="Say more.")]

    await answer_try(client, material_id, "Hm.")
    shown = await settled(client, material_id)
    worked = await work(client, material_id, "Concept C1")

    c1 = concept_of(shown, "C1")
    assert (shown["state"], c1["state"], c1["tries"], c1["reason"]) == (
        "results",
        "not_yet",
        1,
        "Say more.",
    )
    assert (worked.json()["state"], worked.json()["gap"]["try_number"]) == ("gap_unclear", 2)


async def test_a_second_refused_verdict_makes_the_concept_unavailable(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await with_new_question(client, ai)
    ai.scripts["judge"] = [REFUSED]

    await answer_try(client, material_id, "It makes less.")
    shown = await settled(client, material_id)

    c1 = concept_of(shown, "C1")
    assert (shown["state"], c1["state"], c1["unchecked_answers"]) == ("results", "unavailable", 0)
    # It is no gap and no suggestion, it does not count, and it does not hold the next objective.
    assert shown["quiz"]["suggestion"] is None
    assert (shown["objectives"][0]["explained"], shown["objectives"][0]["concept_count"]) == (3, 3)
    assert shown["next"]["title"] == "Objective O2"
    assert can_try_again(shown) == ["C1"]
    # No verdict, so no try.
    assert await mastery_records(empty_database) == [("mastery", 1)] * 3
    lines = [line for line in await ledger_lines(empty_database, "judge") if line.refused_by]
    assert [line.after_refusal for line in lines] == ["offered_new_question", "concept_unavailable"]
    assert {line.concept_id for line in lines} == {c1["id"]}


async def test_two_refused_quiz_answers_on_one_concept_do_not_make_it_unavailable(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    verdicts = [judged(), REFUSED, REFUSED, *[judged()] * 4]
    material_id = await quizzed(client, ai, verdicts)
    shown = await view(client, material_id)
    assert concept_of(shown, "C2")["state"] == "not_asked"

    # Each of the two answers gets its own new question.
    ai.scripts["judge"] = [judged()]
    for left in (["C2"], []):
        ai.scripts["tutor"] = [tried()]
        await again(client, material_id, "C2")
        await answer_try(client, material_id, "It makes less.")
        shown = await settled(client, material_id)
        assert can_try_again(shown) == left

    assert concept_of(shown, "C2")["state"] == "explained"


@pytest.mark.parametrize("late", [judged(), REFUSED], ids=["move on", "refused"])
async def test_a_late_verdict_leaves_the_learner_at_a_newer_question_on_the_same_concept(
    empty_database: Database, clock: FixedClock, storage: LocalStorage, late: AiReply
) -> None:
    held = HeldAi("judge")
    held.release.set()
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        # Each of the two refused answers on C2 gets its own new question.
        material_id = await quizzed(client, held, [judged(), REFUSED, REFUSED, *[judged()] * 4])
        held.scripts["tutor"] = [tried()]
        await again(client, material_id, "C2")
        held.scripts["judge"] = [late]
        held.release.clear()
        await answer_try(client, material_id, "It makes less.")
        await later(client, material_id)
        held.scripts["tutor"] = [tried(question="A second question?")]
        await again(client, material_id, "C2")

        held.release.set()
        shown = await settled(client, material_id)
        held.scripts["judge"] = [judged()]
        answered = await answer_try(client, material_id, "It makes less.")
        after = await settled(client, material_id)

    assert (shown["state"], (shown["gap"] or {}).get("answered")) == ("gap_question", False)
    assert shown["turns"][-1]["text"].endswith("A second question?")
    # The verdict on the newer question still brings the learner back to the results.
    assert (answered.status_code, after["state"]) == (200, "results")


async def test_a_second_cut_off_verdict_never_makes_the_concept_unavailable(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await with_new_question(client, ai, [CUT_OFF, *[judged()] * 6])
    ai.scripts["judge"] = [CUT_OFF]

    await answer_try(client, material_id, "It makes less.")
    shown = await settled(client, material_id)

    # The learner stays, and gets one more question from there.
    assert (shown["state"], shown["gap"]["answered"]) == ("gap_question", True)
    assert (shown["gap"]["can_try_again"], shown["gap"]["can_read_again"]) == (True, False)
    ai.scripts["tutor"] = [tried(question="A third question?")]
    replied = await again(client, material_id, "C1")
    assert replied[-1]["teaching"]["gap"]["answered"] is False
    assert replied[-1]["teaching"]["turns"][-1]["text"].endswith("A third question?")


async def test_a_refused_verdict_on_the_second_try_uses_no_try(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await at_try_question(client, ai)
    ai.scripts["judge"] = [REFUSED, judged("probe", "Not yet.", hint="H.")]
    await answer_try(client, material_id, "It stops.")
    refused = await settled(client, material_id)
    assert (refused["gap"]["try_number"], refused["gap"]["can_try_again"]) == (2, True)

    ai.scripts["tutor"] = [tried(question="Another question?")]
    asked = await again(client, material_id, "C1")
    assert asked[-1]["teaching"]["gap"]["try_number"] == 2
    await answer_try(client, material_id, "Hm.")
    after = await settled(client, material_id)

    # The verdict of the second try brings the third one, as always.
    assert (after["state"], after["gap"]["try_number"]) == ("gap_unclear", 3)
    assert [q.try_number for q in await rows(empty_database, TryQuestion)] == [2, 2]
    async with empty_database.transaction() as db:
        tries = await db.scalars(
            select(QuizAnswer.failure).where(QuizAnswer.try_number == 2).order_by(QuizAnswer.id)
        )
        assert list(tries) == ["refused", None]


async def test_a_refusal_on_the_try_after_a_probe_counts_no_refusal_of_the_try_before(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    # The first try: a refused verdict, and then a probe on the new question.
    material_id = await with_new_question(client, ai)
    ai.scripts["judge"] = [judged("probe", "Not yet.", hint="Say more.")]
    await answer_try(client, material_id, "Hm.")
    await settled(client, material_id)
    await work(client, material_id, "Concept C1")
    ai.scripts["tutor"] = [tried(question="The question of try 2?")]
    await explain(client, material_id, None)
    ai.scripts["judge"] = [REFUSED]

    await answer_try(client, material_id, "Hm.")
    shown = await settled(client, material_id)

    assert (shown["state"], shown["gap"]["can_try_again"]) == ("gap_question", True)
    assert concept_of(shown, "C1")["state"] == "not_yet"


async def test_a_refused_new_question_makes_the_concept_unavailable(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai, C1_REFUSED)
    ai.scripts["tutor"] = [REFUSED]

    failed = await again(client, material_id, "C1")
    shown = await view(client, material_id)

    assert failed[-1] == {
        "type": "failed",
        "detail": "Suro cannot ask a new question on this concept now. You can try again later.",
    }
    assert (shown["state"], concept_of(shown, "C1")["state"]) == ("results", "unavailable")
    [line] = [line for line in await ledger_lines(empty_database, "tutor") if line.refused_by]
    assert (line.after_refusal, line.concept_id) == (
        "concept_unavailable",
        concept_of(shown, "C1")["id"],
    )


@pytest.mark.parametrize(
    "reply",
    [ai_reply("", stop_reason=BROKEN_OFF), tried(question=" ")],
    ids=["broken off", "no question"],
)
async def test_a_new_question_that_fails_leaves_the_concept_as_it_was(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, reply: AiReply
) -> None:
    material_id = await quizzed(client, ai, C1_REFUSED)
    before = await view(client, material_id)
    lines = len(await ledger_lines(empty_database))
    ai.scripts["tutor"] = [reply]

    failed = await again(client, material_id, "C1")

    assert failed[-1]["detail"] == "Suro's reply broke off. Try again."
    assert await view(client, material_id) == before | {"failure": failed[-1]["detail"]}
    assert len(await ledger_lines(empty_database)) == lines + 1


async def test_a_refused_new_question_during_a_try_goes_back_to_the_results(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await at_try_question(client, ai)
    ai.scripts["judge"] = [REFUSED]
    await answer_try(client, material_id, "It stops.")
    await settled(client, material_id)
    ai.scripts["tutor"] = [REFUSED]

    await again(client, material_id, "C1")
    shown = await view(client, material_id)

    assert (shown["state"], shown["gap"]) == ("results", None)
    assert concept_of(shown, "C1")["state"] == "unavailable"
    # It had a probe from the quiz, and it is no open idea while it is unavailable.
    assert concept_of(shown, "C1")["reason"] is None


async def test_a_concept_that_passes_returns_to_its_earlier_state(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await at_try_question(client, ai)
    ai.scripts["judge"] = [REFUSED, judged("move_on")]
    await answer_try(client, material_id, "It stops.")
    await settled(client, material_id)
    ai.scripts["tutor"] = [REFUSED, tried(question="Another question?")]
    await again(client, material_id, "C1")

    passed = (await again(client, material_id, "C1"))[-1]["teaching"]
    left = (await later(client, material_id)).json()
    shown = await work(client, material_id, "Concept C1")

    # The probe of the quiz counts again. The new question waits, and no call writes another one.
    c1 = concept_of(passed, "C1")
    assert (c1["state"], c1["tries"]) == ("not_yet", 1)
    c1 = concept_of(left, "C1")
    assert (c1["can_work"], c1["can_try_again"]) == (True, False)
    assert shown.json()["turns"][-1]["text"] == "Another question?"
    await answer_try(client, material_id, "It makes less.")
    assert concept_of(await settled(client, material_id), "C1")["state"] == "explained"


async def test_a_new_question_that_waits_can_be_opened_again(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await with_new_question(client, ai)
    left = (await later(client, material_id)).json()
    calls = len(ai.requests)

    shown = (await work(client, material_id, "Concept C1")).json()

    c1 = concept_of(left, "C1")
    assert (left["quiz"]["suggestion"], c1["can_work"]) == (
        {"concept_id": c1["id"], "because": "not_checked"},
        True,
    )
    assert (shown["state"], shown["gap"]["try_number"]) == ("gap_question", 1)
    assert shown["turns"][-1]["text"] == TRY_QUESTION
    assert len(ai.requests) == calls


async def test_two_requests_for_a_new_question_at_once_make_one_call(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai, C1_REFUSED)
    ai.scripts["tutor"] = [tried()]
    calls = ai.jobs().count("tutor")

    both = await asyncio.gather(*(ask_again(client, material_id, "C1") for _ in range(2)))

    assert sorted(r.status_code for r in both) == [200, 409]
    assert ai.jobs().count("tutor") == calls + 1


async def test_a_concept_whose_answers_were_all_checked_gets_no_new_question(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai)

    refused = await ask_again(client, material_id, "C1")

    assert (refused.status_code, refused.json()["detail"]) == (409, gap.CANNOT_TRY_AGAIN)


async def test_the_work_on_a_gap_waits_for_the_new_question_of_the_same_concept(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    # C2: the answer to its first question got a probe, and the answer to its second was refused.
    verdicts = [judged(), judged("probe", "Vague.", hint="H."), REFUSED, *[judged()] * 4]
    material_id = await quizzed(client, ai, verdicts)
    assert (await work(client, material_id, "Concept C2")).status_code == 409

    ai.scripts["tutor"] = [tried(), tried(question="Why?")]
    ai.scripts["judge"] = [judged()]
    await again(client, material_id, "C2")
    await answer_try(client, material_id, "It makes less.")
    shown = await settled(client, material_id)

    # The first question is still open, so the learner gets its second try.
    c2 = concept_of(shown, "C2")
    assert (c2["state"], c2["move_ons"], c2["can_work"]) == ("not_yet", 1, True)
    await work(client, material_id, "Concept C2")
    replied = await explain(client, material_id, None)
    assert replied[-1]["teaching"]["gap"]["try_number"] == 2
