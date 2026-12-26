"""Between two objectives, the learner can work on a gap of an earlier one."""

from datetime import timedelta

import httpx
from sqlalchemy import select

from suro.database import Database
from suro.gap import gap
from suro.models import Learner
from suro.teaching import teaching
from tests.gap_support import TRY_QUESTION, answer_try, explain, later, take_break, tried, work
from tests.objective_support import know, quizzed_known, take_quiz
from tests.quiz_support import READ_AGAIN, REFUSED, judged, settled, view
from tests.review_support import in_review
from tests.support import FixedClock, ScriptedAi, concept, objective, split_json
from tests.teaching_support import note_of, rated, said, send, start_ended, tutor_requests


def workable(shown: dict) -> list[str]:
    return [c["name"] for o in shown["objectives"] for c in o["concepts"] if c["can_work"]]


async def after_two_quizzes(client: httpx.AsyncClient, ai: ScriptedAi) -> int:
    """C1 of the first objective is a gap. Every concept of the second one is explained."""
    material_id = await quizzed_known(client, ai, "probe")
    await know(client, material_id, "O2")
    await take_quiz(client, material_id)
    return material_id


async def test_after_a_later_quiz_the_learner_works_on_a_gap_of_an_earlier_objective(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await after_two_quizzes(client, ai)
    before = await view(client, material_id)
    clock.time += timedelta(minutes=1)
    ai.scripts |= {"tutor": [tried("Think of food as fuel.")], "judge": [judged()]}

    worked = (await work(client, material_id, "Concept C1")).json()
    await explain(client, material_id, "Why?")
    question = await view(client, material_id)
    await answer_try(client, material_id, "It makes less.")
    done = await settled(client, material_id)

    assert workable(before) == ["Concept C1"]
    assert (worked["state"], worked["gap"]["concept"]) == ("gap_unclear", "Concept C1")
    # O1 is on pages 1 and 2.
    assert ai.page_count(tutor_requests(ai)[-1]) == 2
    # The new turns come at the end of the whole conversation.
    assert question["turns"] == [
        *before["turns"],
        {"role": "learner", "text": "Why?"},
        {"role": "tutor", "text": f"Think of food as fuel.\n\n{TRY_QUESTION}"},
    ]
    assert [c["name"] for c in done["quiz"]["results"]] == ["Concept C3", "Concept C4"]
    assert (done["state"], done["next"]["title"]) == ("results", "Objective O3")
    assert done["objectives"][0]["explained"] == 2


async def test_a_break_stays_after_the_learner_leaves_a_gap_of_an_earlier_objective(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await after_two_quizzes(client, ai)
    await take_break(client, material_id)
    await work(client, material_id, "Concept C1")

    left = await later(client, material_id)

    assert left.json()["state"] == "on_break"


async def test_during_a_later_objective_no_gap_can_start(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [said(asks=False)]
    material_id = await quizzed_known(client, ai, "probe")
    between = await view(client, material_id)
    await start_ended(client, material_id)

    in_teaching = await view(client, material_id)
    refused = await work(client, material_id, "Concept C1")

    assert (workable(between), workable(in_teaching)) == (["Concept C1"], [])
    assert (refused.status_code, refused.json()["detail"]) == (409, gap.NOT_NOW)
    assert (await send(client, material_id, "Go on."))[-1]["type"] == "replied"
    assert "Concept C3" in note_of(tutor_requests(ai)[-1])


async def test_after_an_objective_with_no_quiz_question_an_earlier_gap_can_be_worked_on(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    bare = [concept("C3") | {"questions": []}, concept("C4") | {"questions": []}]
    split = split_json([objective("O1", [concept("C1"), concept("C2")]), objective("O2", bare)])
    material_id = await in_review(client, ai, split)
    ai.scripts |= {"judge": [judged("probe", "It is vague."), judged()], "tutor": [said()]}
    ai.scripts |= {"tutor_rating": rated("strong"), "tutor_move": [said()]}
    await know(client, material_id, "O1")
    await take_quiz(client, material_id)
    await start_ended(client, material_id)
    for _ in range(2):
        await send(client, material_id, "Strong.")
    ended = await view(client, material_id)

    worked = await work(client, material_id, "Concept C1")

    assert (ended["state"], ended["every_objective_done"]) == ("ended", True)
    assert workable(ended) == ["Concept C1"]
    assert (worked.status_code, worked.json()["state"]) == (200, "gap_unclear")


async def test_no_gap_can_start_while_the_next_objective_opens(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_known(client, ai, "probe")
    async with empty_database.transaction() as db:
        (await db.scalars(select(Learner))).one().step_started_at = clock.now()

    refused = await work(client, material_id, "Concept C1")

    assert (refused.status_code, refused.json()["detail"]) == (409, teaching.BUSY)


async def test_an_answer_of_an_earlier_quiz_that_suro_could_not_read_can_be_read_again(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_known(client, ai)
    ai.scripts["judge"] = [ConnectionError("The network is down."), judged()]
    await know(client, material_id, "O2")
    await take_quiz(client, material_id)
    await know(client, material_id, "O3")
    before = await take_quiz(client, material_id)

    again = await client.post(READ_AGAIN.format(material_id))
    after = await settled(client, material_id)

    assert (before["quiz"]["unread"], before["objectives"][1]["explained"]) == (1, 1)
    assert before["objectives"][1]["concepts"][0]["unchecked_answers"] == 1
    # The results of the last quiz stay while Suro reads an answer of an earlier one.
    assert again.json()["quiz"]["reading"]
    assert len(again.json()["quiz"]["results"]) == 2
    # The earlier objective keeps what the learner already saw of it.
    assert again.json()["objectives"][1]["explained"] == 1
    assert (after["quiz"]["unread"], after["objectives"][1]["explained"]) == (0, 2)


async def test_the_card_of_a_try_tells_the_state_of_its_own_answer_and_of_no_other(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_known(client, ai, "probe")
    # An answer of the second quiz breaks. It can be read again.
    ai.scripts["judge"] = [ConnectionError("The network is down."), judged()]
    await know(client, material_id, "O2")
    await take_quiz(client, material_id)
    ai.scripts |= {"tutor": [tried()], "judge": [REFUSED, judged()]}
    await work(client, material_id, "Concept C1")
    await explain(client, material_id, None)
    await answer_try(client, material_id, "It makes less.")

    refused = await settled(client, material_id)
    other_read = (await client.post(READ_AGAIN.format(material_id))).json()
    await settled(client, material_id)

    assert (refused["gap"]["answered"], refused["quiz"]["unread"]) == (True, 1)
    assert (refused["gap"]["reading"], refused["gap"]["can_read_again"]) == (False, False)
    assert (other_read["quiz"]["reading"], other_read["gap"]["reading"]) == (True, False)


async def test_the_card_of_a_try_offers_to_read_its_own_broken_answer_again(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_known(client, ai, "probe")
    ai.scripts |= {"tutor": [tried()], "judge": [ConnectionError("Down."), judged()]}
    await work(client, material_id, "Concept C1")
    await explain(client, material_id, None)

    first = (await answer_try(client, material_id, "It makes less.")).json()
    broken = await settled(client, material_id)

    assert (first["gap"]["reading"], first["gap"]["can_read_again"]) == (True, False)
    assert (broken["gap"]["reading"], broken["gap"]["can_read_again"]) == (False, True)
