"""The learner leaves a concept of "Try again" for later, and comes back to it."""

import asyncio
from datetime import timedelta

import httpx

from suro.database import Database
from suro.gap import gap
from suro.outside import OutsideServices
from suro.outside.storage import LocalStorage
from tests.gap_support import later, take_break, work
from tests.objective_support import know, take_quiz
from tests.quiz_support import QUIZ_START, REFUSED, judged, view
from tests.refusal_support import (
    again,
    concept_of,
    quiz_questions,
    quizzed_but_c1,
    states,
    taught_but_c1,
)
from tests.review_support import in_review
from tests.support import FixedClock, HeldAi, ScriptedAi, open_client
from tests.teaching_support import rated, said, send, start_ended


async def test_the_learner_can_leave_a_concept_of_try_again_and_the_next_objective_opens(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_but_c1(client, ai)
    before = await view(client, material_id)
    ai.scripts["tutor"] = [said("Here is C1."), said("Here is C3.")]
    during = (await again(client, material_id, "C1"))[-1]["teaching"]
    ai.scripts["tutor_rating"] = rated("weak")
    await send(client, material_id, "Weak.")

    left = (await later(client, material_id)).json()
    opened = await start_ended(client, material_id)

    assert (before["try_again_on"], during["try_again_on"]) == (None, "Concept C1")
    assert (left["state"], left["try_again_on"]) == ("results", None)
    assert left["next"] == before["next"]
    c1 = concept_of(left, "C1")
    assert (c1["state"], c1["can_work"], c1["can_try_again"]) == ("not_asked", True, False)
    assert concept_of(left, "C2")["state"] == "explained"
    assert opened[-1]["teaching"]["turns"][-1]["text"] == "Here is C3."


async def test_a_concept_that_waits_goes_on_with_its_quiz_and_no_ai_call(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_but_c1(client, ai)
    ai.scripts["tutor"] = [said("Here is C1.")]
    await again(client, material_id, "C1")
    await later(client, material_id)
    calls = len(ai.requests)

    back = (await work(client, material_id, "Concept C1")).json()

    assert len(ai.requests) == calls
    assert (back["state"], back["next"], back["try_again_on"]) == ("ended", None, "Concept C1")
    # The learner can leave it once more, and come back once more.
    assert (await later(client, material_id)).json()["state"] == "results"
    await work(client, material_id, "Concept C1")
    assert await quiz_questions(client, material_id) == ["Question 1 on C1?"]
    after = await view(client, material_id)
    assert (after["state"], states(after)) == ("results", ["explained", "explained"])
    assert after["next"]["title"] == "Objective O2"


async def test_a_concept_that_the_learner_leaves_before_the_quiz_is_not_in_that_quiz(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await taught_but_c1(client, ai)
    ai.scripts["tutor"] = [said("Here is C1.")]
    await again(client, material_id, "C1")

    left = (await later(client, material_id)).json()

    assert (left["state"], concept_of(left, "C1")["can_work"]) == ("ended", True)
    assert await quiz_questions(client, material_id) == ["Question 1 on C2?", "Question 2 on C2?"]
    after = await view(client, material_id)
    assert (after["state"], after["next"]["title"]) == ("results", "Objective O2")
    # It still waits, and its own quiz comes when the learner goes on with it.
    await work(client, material_id, "Concept C1")
    assert await quiz_questions(client, material_id) == ["Question 1 on C1?"]


async def test_a_concept_that_waits_joins_the_quiz_when_the_learner_comes_back_before_it(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await taught_but_c1(client, ai)
    ai.scripts["tutor"] = [said("Here is C1.")]
    await again(client, material_id, "C1")
    await later(client, material_id)

    back = (await work(client, material_id, "Concept C1")).json()

    assert (back["state"], concept_of(back, "C1")["can_work"]) == ("ended", False)
    assert await quiz_questions(client, material_id) == [
        "Question 1 on C1?",
        "Question 1 on C2?",
        "Question 2 on C2?",
    ]


async def test_leaving_a_concept_of_an_earlier_objective_goes_back_to_the_later_one(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_but_c1(client, ai)
    await know(client, material_id, "O2")
    await take_quiz(client, material_id)
    await take_break(client, material_id)
    clock.time += timedelta(minutes=1)
    ai.scripts["tutor"] = [said("Here is C1.")]
    await again(client, material_id, "C1")

    left = (await later(client, material_id)).json()

    assert (left["state"], left["next"]["title"]) == ("on_break", "Objective O3")
    await work(client, material_id, "Concept C1")
    assert await quiz_questions(client, material_id) == ["Question 1 on C1?"]
    assert (await view(client, material_id))["state"] == "on_break"


async def test_the_quiz_after_try_again_and_the_usual_teaching_cannot_be_left(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [REFUSED, said("Here is C2.")]
    material_id = await in_review(client, ai)
    await start_ended(client, material_id)
    teaching = await later(client, material_id)
    ai.scripts["tutor_rating"] = rated("strong")
    ai.scripts["tutor_move"] = [said("All done.", asks=False)]
    ai.scripts["judge"] = [judged()]
    await send(client, material_id, "Strong.")
    await quiz_questions(client, material_id)
    ai.scripts["tutor"] = [said("Here is C1.")]
    await again(client, material_id, "C1")
    await send(client, material_id, "Strong.")
    quiz = (await client.post(QUIZ_START.format(material_id))).json()

    in_the_quiz = await later(client, material_id)

    assert quiz["try_again_on"] is None
    assert [r.status_code for r in (teaching, in_the_quiz)] == [409, 409]


async def test_leaving_while_suro_replies_is_refused(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi("tutor_rating")
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        held.release.set()
        material_id = await quizzed_but_c1(client, held)
        held.scripts["tutor"] = [said("Here is C1.")]
        await again(client, material_id, "C1")
        held.asked.clear()
        held.release.clear()
        reply = asyncio.create_task(send(client, material_id, "Strong."))
        await held.asked.wait()

        refused = await later(client, material_id)
        held.release.set()
        await reply

    assert refused.status_code == 409


async def test_a_concept_that_waits_is_refused_while_a_quiz_question_of_a_later_objective_is_open(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_but_c1(client, ai)
    ai.scripts["tutor"] = [said("Here is C1.")]
    await again(client, material_id, "C1")
    await later(client, material_id)
    await know(client, material_id, "O2")
    before = await view(client, material_id)

    refused = await work(client, material_id, "Concept C1")
    after = await view(client, material_id)

    assert (refused.status_code, refused.json().get("detail")) == (409, gap.QUESTION_OPEN)
    assert before["state"] == after["state"] == "quiz"
    assert after["turns"] == before["turns"]
