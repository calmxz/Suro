"""The work on a gap that the final assessment left: see ADR 0029."""

from datetime import timedelta

import httpx

from suro.database import Database
from suro.outside import OutsideServices
from suro.outside.storage import LocalStorage
from tests.assessment_support import (
    assessed,
    new_try,
    once_read,
    quizzed_all,
    reply_to,
    start,
)
from tests.gap_support import answer_try, explain, later, tried, work
from tests.quiz_support import (
    REFUSED,
    judge_requests,
    judge_tasks,
    judged,
    settled,
    until,
    view,
)
from tests.refusal_support import concept_of
from tests.support import FixedClock, HeldAi, ScriptedAi, open_client
from tests.teaching_support import note_of, said, tutor_requests


async def test_a_move_on_for_the_last_gap_of_the_final_assessment_makes_the_session_complete(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    # The quiz found no gap.
    material_id = await quizzed_all(client, ai)
    shown = await assessed(client, ai, clock, material_id, "reteach")
    c1 = concept_of(shown, "C1")
    assert (c1["state"], c1["can_work"]) == ("not_yet", True)
    assert shown["assessment"]["complete"] is False

    worked = (await work(client, material_id, "Concept C1")).json()
    assert (worked["gap"]["missing"], worked["gap"]["try_number"]) == ("Hint: reteach.", 2)
    shown = await new_try(client, ai, material_id, "move_on")

    assert (concept_of(shown, "C1")["state"], shown["state"]) == ("explained", "results")
    assert shown["assessment"]["complete"] is True


async def test_a_gap_of_the_final_assessment_gets_two_new_tries_also_after_three_in_the_quiz(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai, "probe")
    clock.time += timedelta(minutes=1)
    await work(client, material_id, "Concept C1")
    await new_try(client, ai, material_id, "probe")
    shown = await new_try(client, ai, material_id, "move_on", "All of it.")
    assert concept_of(shown, "C1")["tries"] == 3

    await assessed(client, ai, clock, material_id, "reteach")
    worked = (await work(client, material_id, "Concept C1")).json()
    assert (worked["state"], worked["gap"]["try_number"]) == ("gap_unclear", 2)
    shown = await new_try(client, ai, material_id, "probe")
    assert (shown["state"], shown["gap"]["try_number"]) == ("gap_unclear", 3)
    # The reason is the one of the newest answer.
    assert shown["gap"]["missing"] == "Try hint: probe."
    shown = await new_try(client, ai, material_id, "reteach", "Still all of it.")

    assert (shown["state"], concept_of(shown, "C1")["tries"]) == ("gap_last", 3)
    ai.scripts["tutor"] = [said("Here it is again.", asks=False)]
    await explain(client, material_id, None)
    assert "The try reason of a reteach." in note_of(tutor_requests(ai)[-1])


async def test_a_procedure_with_two_missing_parts_needs_a_move_on_for_each(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai)
    await assessed(client, ai, clock, material_id, "move_on", "reteach", "reteach")

    await work(client, material_id, "Concept C2")
    shown = await new_try(client, ai, material_id, "move_on")
    c2 = concept_of(shown, "C2")
    assert (c2["state"], c2["move_ons"], shown["assessment"]["complete"]) == ("not_yet", 1, False)
    await work(client, material_id, "Concept C2")
    shown = await new_try(client, ai, material_id, "move_on")

    assert concept_of(shown, "C2")["state"] == "explained"
    assert shown["assessment"]["complete"] is True


async def test_the_learner_can_work_on_a_gap_of_a_concept_with_no_quiz_question(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai)
    shown = await assessed(client, ai, clock, material_id, o2=("move_on", "reteach"))
    assert concept_of(shown, "C4")["state"] == "not_yet"

    assert (await work(client, material_id, "Concept C4")).status_code == 200
    shown = await new_try(client, ai, material_id, "move_on")

    assert concept_of(shown, "C4")["state"] == "explained"


async def test_a_quiz_answer_that_suro_could_not_check_does_not_count_after_the_final_assessment(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai, REFUSED)
    before = concept_of(await view(client, material_id), "C1")
    assert (before["unchecked_answers"], before["can_try_again"]) == (1, True)

    c1 = concept_of(await assessed(client, ai, clock, material_id, "reteach"), "C1")

    assert (c1["state"], c1["unchecked_answers"]) == ("not_yet", 0)
    assert (c1["can_try_again"], c1["can_work"]) == (False, True)


async def test_the_open_question_of_an_earlier_try_does_not_come_back_after_the_final_assessment(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai, "probe")
    await work(client, material_id, "Concept C1")
    ai.scripts["tutor"] = [tried(question="The old question?")]
    await explain(client, material_id, None)
    await later(client, material_id)
    await assessed(client, ai, clock, material_id, "reteach")

    worked = (await work(client, material_id, "Concept C1")).json()

    # The final assessment says what is missing now.
    assert (worked["state"], worked["gap"]["missing"]) == ("gap_unclear", "Hint: reteach.")


async def test_a_new_try_whose_verdict_was_refused_brings_a_new_question_for_the_same_try(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai)
    await assessed(client, ai, clock, material_id, "reteach")
    await work(client, material_id, "Concept C1")
    await new_try(client, ai, material_id, REFUSED)
    shown = (await later(client, material_id)).json()
    c1 = concept_of(shown, "C1")
    assert (c1["unchecked_answers"], c1["can_try_again"], c1["tries"]) == (1, True, 1)

    ai.scripts["tutor"] = [tried(question="Another question?")]
    shown = (
        await client.post(f"/api/materials/{material_id}/gap/again", json={"concept_id": c1["id"]})
    ).status_code
    assert shown == 200
    ai.scripts["judge"] = [judged()]
    assert (await answer_try(client, material_id, "My answer.")).status_code == 200
    shown = await settled(client, material_id)

    c1 = concept_of(shown, "C1")
    assert (c1["state"], c1["tries"], c1["unchecked_answers"]) == ("explained", 2, 0)


async def test_the_tutor_gets_the_reason_of_the_hint_that_the_learner_reads_on_a_procedure(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    ai = HeldAi("nothing")
    async with open_client(empty_database, OutsideServices(ai, clock, storage)) as client:
        material_id = await quizzed_all(client, ai)
        clock.time += timedelta(minutes=1)
        await start(client, material_id)
        await reply_to(client, material_id)
        await once_read(client, material_id)
        # The judge reads the answer to "use" for longer than the one to "why".
        for job, verdict in (("judge", "probe"), ("nothing", "reteach")):
            ai.job = job
            ai.scripts["judge"] = [
                judged(verdict, f"The full reason of a {verdict}.", hint=f"Hint: {verdict}.")
            ]
            before = len(judge_requests(ai))
            await reply_to(client, material_id)
            await until(lambda asked=before: len(judge_requests(ai)) > asked)
        await until(lambda: len(judge_tasks()) == 1)
        ai.release.set()
        shown = await once_read(client, material_id)
        assert concept_of(shown, "C2")["reason"] == "Hint: probe."
        clock.time += timedelta(minutes=1)
        await work(client, material_id, "Concept C2")
        ai.scripts["tutor"] = [tried()]
        await explain(client, material_id, None)

    assert "The full reason of a probe." in note_of(tutor_requests(ai)[-1])
