"""Between two objectives, the learner can work on a gap of an earlier one."""

from datetime import timedelta

import httpx

from suro import gap
from tests.gap_support import TRY_QUESTION, answer_try, explain, later, take_break, tried, work
from tests.objective_support import know, quizzed_known, take_quiz
from tests.quiz_support import READ_AGAIN, judged, settled, view
from tests.support import FixedClock, ScriptedAi
from tests.teaching_support import note_of, said, send, start_ended, tutor_requests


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
    assert (after["quiz"]["unread"], after["objectives"][1]["explained"]) == (0, 2)
