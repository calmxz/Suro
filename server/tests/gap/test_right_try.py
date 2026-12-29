"""A right answer to a new try, while another question of the concept is still open.

Point 3 of ADR 0034 lists the cases. Most tests here use a new question from before it.
"""

from datetime import timedelta

import httpx
import pytest

from suro.database import Database
from suro.outside import BROKEN_OFF, OutsideServices
from suro.outside.storage import LocalStorage
from tests.assessment_support import assessed, new_try, quizzed_all
from tests.gap_support import answer_try, explain, later, quizzed, tried, work
from tests.quiz_support import READ_AGAIN, REFUSED, judged, settled, view
from tests.refusal_support import again, concept_of
from tests.support import FixedClock, HeldAi, ScriptedAi, ai_reply, open_client

# The questions in order: C1, C2 twice, C3 twice, C4 twice. The learner missed both of C2.
C2_MISSED = [
    judged(),
    judged("reteach", "The first reason.", hint="The first hint."),
    judged("probe", "The second reason.", hint="The second hint."),
    *[judged()] * 4,
]


async def test_after_a_right_new_try_the_view_says_so_while_another_question_is_open(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai, C2_MISSED)
    await work(client, material_id, "Concept C2")

    shown = await new_try(client, ai, material_id, "move_on", for_one_in=empty_database)

    c2 = concept_of(shown, "C2")
    assert (c2["state"], c2["reason"]) == ("not_yet", "The second hint.")
    assert c2["latest_try_right"] is True
    assert c2["open_question"] == "Question 2 on C2?"
    assert shown["quiz"]["suggestion"] == {"concept_id": c2["id"], "because": "close"}


async def test_the_start_of_the_next_try_knows_that_the_latest_answer_was_right(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai, C2_MISSED)
    await work(client, material_id, "Concept C2")
    await new_try(client, ai, material_id, "move_on", for_one_in=empty_database)

    shown = (await work(client, material_id, "Concept C2")).json()

    assert (shown["state"], shown["gap"]["try_number"]) == ("gap_unclear", 3)
    assert shown["gap"]["missing"] == "The second hint."
    assert shown["gap"]["latest_try_right"] is True


@pytest.mark.parametrize("verdict", ["probe", "reteach"])
async def test_a_new_try_with_no_move_on_is_not_right(
    client: httpx.AsyncClient, ai: ScriptedAi, verdict: str
) -> None:
    material_id = await quizzed(client, ai, C2_MISSED)
    await work(client, material_id, "Concept C2")

    shown = await new_try(client, ai, material_id, verdict)

    assert shown["state"] == "gap_unclear"
    assert concept_of(shown, "C2")["latest_try_right"] is False
    assert shown["gap"]["latest_try_right"] is False


async def test_after_a_right_new_try_a_later_one_with_no_move_on_is_the_latest(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai, C2_MISSED)
    await work(client, material_id, "Concept C2")
    await new_try(client, ai, material_id, "move_on", for_one_in=empty_database)
    await work(client, material_id, "Concept C2")

    shown = await new_try(client, ai, material_id, "probe")

    assert (shown["state"], shown["gap"]["latest_try_right"]) == ("gap_last", False)
    assert concept_of(shown, "C2")["latest_try_right"] is False


@pytest.mark.parametrize("missed", [1, 2])
async def test_a_quiz_with_one_right_and_one_missed_answer_is_no_right_try(
    client: httpx.AsyncClient, ai: ScriptedAi, missed: int
) -> None:
    verdicts = [judged()] * 7
    verdicts[missed] = judged("probe", "The reason.", hint="The hint.")
    material_id = await quizzed(client, ai, verdicts)

    shown = await view(client, material_id)

    c2 = concept_of(shown, "C2")
    assert (c2["state"], c2["move_ons"], c2["latest_try_right"]) == ("not_yet", 1, False)
    worked = (await work(client, material_id, "Concept C2")).json()
    assert worked["gap"]["latest_try_right"] is False


async def test_a_concept_that_a_right_try_explains_has_no_open_question(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai, [judged("probe"), *[judged()] * 6])
    await work(client, material_id, "Concept C1")

    c1 = concept_of(await new_try(client, ai, material_id, "move_on"), "C1")

    assert (c1["state"], c1["latest_try_right"], c1["open_question"]) == (
        "explained",
        False,
        None,
    )


async def test_while_suro_reads_a_newer_answer_the_latest_one_is_not_known_to_be_right(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi("judge")
    held.release.set()
    async with open_client(empty_database, OutsideServices(held, clock, storage)) as client:
        material_id = await quizzed(client, held, C2_MISSED)
        await work(client, material_id, "Concept C2")
        await new_try(client, held, material_id, "move_on", for_one_in=empty_database)
        await work(client, material_id, "Concept C2")
        held.scripts["tutor"] = [tried()]
        await explain(client, material_id, None)
        open_question = await view(client, material_id)
        held.release.clear()
        await answer_try(client, material_id, "My answer.")
        shown = await view(client, material_id)
        held.release.set()

    assert concept_of(open_question, "C2")["latest_try_right"] is True
    assert (shown["gap"]["reading"], shown["gap"]["latest_try_right"]) == (True, False)
    c2 = concept_of(shown, "C2")
    assert (c2["state"], c2["latest_try_right"]) == ("not_yet", False)


async def test_a_newer_answer_that_suro_could_not_check_is_not_known_to_be_right(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai, C2_MISSED)
    await work(client, material_id, "Concept C2")
    await new_try(client, ai, material_id, "move_on", for_one_in=empty_database)
    await work(client, material_id, "Concept C2")

    await new_try(client, ai, material_id, REFUSED)
    shown = (await later(client, material_id)).json()

    c2 = concept_of(shown, "C2")
    assert (c2["state"], c2["unchecked_answers"]) == ("not_yet", 1)
    assert c2["latest_try_right"] is False


async def test_an_older_answer_that_suro_reads_later_does_not_become_the_latest(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    # On C2, the first answer was refused, and the call on the second one broke.
    broken = ai_reply("", stop_reason=BROKEN_OFF)
    verdicts = [judged(), REFUSED, broken, *[judged()] * 4]
    material_id = await quizzed(client, ai, verdicts)
    ai.scripts["tutor"] = [tried()]
    await again(client, material_id, "C2")
    ai.scripts["judge"] = [judged()]
    await answer_try(client, material_id, "My answer.")
    before = concept_of(await settled(client, material_id), "C2")
    # The open question has no hint yet.
    assert (before["reason"], before["latest_try_right"]) == (None, True)
    assert before["open_question"] == "Question 2 on C2?"

    clock.time += timedelta(minutes=1)
    ai.scripts["judge"] = [judged("probe", "The late reason.", hint="The late hint.")]
    assert (await client.post(READ_AGAIN.format(material_id))).status_code == 200

    c2 = concept_of(await settled(client, material_id), "C2")
    assert (c2["reason"], c2["latest_try_right"]) == ("The late hint.", True)


async def test_the_open_question_has_the_words_that_the_learner_answered_last(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    # Suro could not check either answer on C2, and each one brings a new question.
    material_id = await quizzed(client, ai, [judged(), REFUSED, REFUSED, *[judged()] * 4])
    ai.scripts["tutor"] = [tried(question="In place of question 1?")]
    await again(client, material_id, "C2")
    ai.scripts["judge"] = [ai_reply("", stop_reason=BROKEN_OFF)]
    await answer_try(client, material_id, "My answer.")
    await settled(client, material_id)
    await later(client, material_id)
    ai.scripts["tutor"] = [tried(question="In place of question 2?")]
    await again(client, material_id, "C2")

    ai.scripts["judge"] = [judged()]
    await answer_try(client, material_id, "My answer.")

    c2 = concept_of(await settled(client, material_id), "C2")
    assert (c2["state"], c2["latest_try_right"]) == ("not_yet", True)
    assert c2["open_question"] == "In place of question 1?"


async def test_after_the_final_assessment_the_view_says_when_the_latest_new_try_was_right(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai)
    shown = await assessed(client, ai, clock, material_id, "move_on", "reteach", "reteach")
    assert concept_of(shown, "C2")["latest_try_right"] is False

    await work(client, material_id, "Concept C2")
    shown = await new_try(client, ai, material_id, "move_on", for_one_in=empty_database)

    [c2] = [c for c in shown["assessment"]["results"] if c["name"] == "Concept C2"]
    assert (c2["state"], c2["reason"], c2["latest_try_right"]) == (
        "not_yet",
        "Hint: reteach.",
        True,
    )
    assert c2["open_question"] == "New why question 1 on C2?"
    worked = (await work(client, material_id, "Concept C2")).json()
    assert worked["gap"]["latest_try_right"] is True

    # The third try counts for the other question.
    shown = await new_try(client, ai, material_id, "probe")
    assert concept_of(shown, "C2")["latest_try_right"] is False


async def test_a_right_try_of_the_quiz_does_not_count_after_the_final_assessment(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai, "move_on", "reteach", "reteach")
    clock.time += timedelta(minutes=1)
    await work(client, material_id, "Concept C2")
    shown = await new_try(client, ai, material_id, "move_on", for_one_in=empty_database)
    assert concept_of(shown, "C2")["latest_try_right"] is True

    shown = await assessed(client, ai, clock, material_id, "move_on", "reteach")

    c2 = concept_of(shown, "C2")
    assert (c2["state"], c2["latest_try_right"]) == ("not_yet", False)
