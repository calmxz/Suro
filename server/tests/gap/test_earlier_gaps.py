"""Between two objectives, the learner can work on a gap of an earlier one."""

from datetime import timedelta

import httpx
from sqlalchemy import select

from suro.database import Database
from suro.gap import gap
from suro.models import Learner
from suro.outside import OutsideServices
from suro.outside.storage import LocalStorage
from suro.teaching import teaching
from tests.assessment_support import new_try, quizzed_all
from tests.gap_support import TRY_QUESTION, answer_try, explain, later, take_break, tried, work
from tests.objective_support import know, quizzed_known, take_quiz
from tests.quiz_support import (
    QUIZ_START,
    READ_AGAIN,
    REFUSED,
    answer,
    judged,
    settled,
    view,
)
from tests.refusal_support import again, concept_of, quizzed_but_c1
from tests.review_support import in_review
from tests.support import (
    FixedClock,
    HeldAi,
    ScriptedAi,
    concept,
    objective,
    open_client,
    split_json,
)
from tests.teaching_support import note_of, rated, said, send, start_ended, tutor_requests


def workable(shown: dict) -> list[str]:
    return [c["name"] for o in shown["objectives"] for c in o["concepts"] if c["can_work"]]


def results(shown: dict) -> list[str]:
    return [c["name"] for c in shown["quiz"]["results"]]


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
    assert results(done) == ["Concept C1", "Concept C2"]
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


async def after_an_objective_with_no_question(client: httpx.AsyncClient, ai: ScriptedAi) -> int:
    """C1 of the first objective is a gap. The second one is taught, and it has no quiz question."""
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
    return material_id


async def test_after_an_objective_with_no_quiz_question_an_earlier_gap_can_be_worked_on(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await after_an_objective_with_no_question(client, ai)
    ended = await view(client, material_id)

    worked = await work(client, material_id, "Concept C1")

    assert (ended["state"], ended["every_objective_done"]) == ("ended", True)
    assert workable(ended) == ["Concept C1"]
    assert (worked.status_code, worked.json()["state"]) == (200, "gap_unclear")


async def test_when_an_objective_with_no_quiz_question_ends_the_results_of_the_earlier_quiz_show(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await after_an_objective_with_no_question(client, ai)

    shown = await view(client, material_id)

    assert shown["state"] == "ended"
    assert results(shown) == ["Concept C1", "Concept C2"]
    c1 = concept_of(shown, "C1")
    assert shown["quiz"]["suggestion"] == {"concept_id": c1["id"], "because": "close"}


async def test_after_an_objective_with_no_quiz_question_a_new_try_shows_the_results_of_its_objective(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await after_an_objective_with_no_question(client, ai)
    await work(client, material_id, "Concept C1")

    shown = await new_try(client, ai, material_id, "move_on")

    assert (shown["state"], shown["every_objective_done"]) == ("ended", True)
    assert results(shown) == ["Concept C1", "Concept C2"]
    assert shown["quiz"]["results"][0]["state"] == "explained"


async def test_on_a_break_a_new_try_shows_the_results_of_its_objective(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await after_two_quizzes(client, ai)
    await take_break(client, material_id)
    await work(client, material_id, "Concept C1")

    shown = await new_try(client, ai, material_id, "move_on")

    assert shown["state"] == "on_break"
    assert results(shown) == ["Concept C1", "Concept C2"]


async def test_after_the_last_quiz_a_right_try_with_another_open_question_shows_its_words_and_hint(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    # C2 of the first objective has two questions, and the learner missed both.
    missed = judged("probe", "The reason.", hint="The hint.")
    material_id = await quizzed_all(client, ai, "move_on", missed, missed)
    await work(client, material_id, "Concept C2")

    shown = await new_try(client, ai, material_id, "move_on", for_one_in=empty_database)

    assert (shown["state"], shown["every_objective_done"]) == ("results", True)
    assert results(shown) == ["Concept C1", "Concept C2"]
    c2 = shown["quiz"]["results"][1]
    assert (c2["state"], c2["latest_try_right"]) == ("not_yet", True)
    assert c2["reason"] == "The hint."
    assert shown["quiz"]["suggestion"] == {"concept_id": c2["id"], "because": "close"}


async def test_with_no_open_idea_in_the_results_the_suggestion_names_one_of_the_newest_objective(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_known(client, ai, "probe")
    ai.scripts["judge"] = [judged("reteach"), judged()]
    await know(client, material_id, "O2")
    await take_quiz(client, material_id)
    await work(client, material_id, "Concept C1")

    shown = await new_try(client, ai, material_id, "move_on")
    worked = await work(client, material_id, "Concept C3")

    assert results(shown) == ["Concept C1", "Concept C2"]
    c3 = concept_of(shown, "C3")
    assert shown["quiz"]["suggestion"] == {"concept_id": c3["id"], "because": "first"}
    assert (worked.status_code, worked.json()["state"]) == (200, "gap_unclear")


async def spend_tries(
    client: httpx.AsyncClient, ai: ScriptedAi, material_id: int, name: str
) -> dict:
    """The learner uses up the two new tries on the concept, and leaves it."""
    await work(client, material_id, name)
    await new_try(client, ai, material_id, "reteach")
    await new_try(client, ai, material_id, "reteach", "All of it.")
    return (await later(client, material_id)).json()


async def test_with_no_try_left_in_the_results_and_no_gap_in_the_newest_objective_suro_says_so(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await after_two_quizzes(client, ai)

    shown = await spend_tries(client, ai, material_id, "Concept C1")

    assert results(shown) == ["Concept C1", "Concept C2"]
    assert shown["quiz"]["suggestion"] == {"concept_id": None, "because": "no_tries_left"}


async def test_suro_does_not_say_that_no_try_is_left_while_an_open_idea_in_the_results_has_one(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_known(client, ai, "probe")
    ai.scripts["judge"] = [judged("reteach"), judged()]
    await know(client, material_id, "O2")
    await take_quiz(client, material_id)
    await spend_tries(client, ai, material_id, "Concept C3")
    # The answer on C1 gets no verdict, so C1 keeps its try, and no new one can start.
    await work(client, material_id, "Concept C1")
    ai.scripts |= {"tutor": [tried()], "judge": [ConnectionError("The network is down.")]}
    await explain(client, material_id, None)
    await answer_try(client, material_id, "It makes less.")
    await settled(client, material_id)

    shown = (await later(client, material_id)).json()

    assert results(shown) == ["Concept C1", "Concept C2"]
    assert shown["quiz"]["suggestion"] == {"concept_id": None, "because": "cannot_ask"}


async def test_leaving_a_concept_with_no_new_answer_keeps_the_results(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_known(client, ai, "probe", "probe")
    await know(client, material_id, "O2")
    after_quiz = await take_quiz(client, material_id)

    await work(client, material_id, "Concept C1")
    left = (await later(client, material_id)).json()
    await work(client, material_id, "Concept C1")
    after_try = await new_try(client, ai, material_id, "move_on")
    await work(client, material_id, "Concept C2")
    left_again = (await later(client, material_id)).json()

    assert results(after_quiz) == results(left) == ["Concept C3", "Concept C4"]
    assert left["quiz"] == after_quiz["quiz"]
    assert results(after_try) == results(left_again) == ["Concept C1", "Concept C2"]
    assert left_again["quiz"] == after_try["quiz"]


async def test_leaving_a_concept_after_a_try_with_no_move_on_shows_its_objective_with_the_hint(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await after_two_quizzes(client, ai)
    await work(client, material_id, "Concept C1")
    await new_try(client, ai, material_id, "probe")

    shown = (await later(client, material_id)).json()

    assert results(shown) == ["Concept C1", "Concept C2"]
    assert shown["quiz"]["results"][0]["reason"] == "Try hint: probe."


async def test_the_quiz_of_the_next_objective_brings_its_own_results_after_a_new_try(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await after_two_quizzes(client, ai)
    await work(client, material_id, "Concept C1")
    await new_try(client, ai, material_id, "move_on")
    await know(client, material_id, "O3")

    shown = await take_quiz(client, material_id)

    assert results(shown) == ["Concept C5", "Concept C6"]


async def test_the_results_follow_the_quiz_after_try_again_only_once_suro_has_read_it(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi("judge")
    held.release.set()
    async with open_client(empty_database, OutsideServices(held, clock, storage)) as client:
        material_id = await quizzed_but_c1(client, held)
        await know(client, material_id, "O2")
        await take_quiz(client, material_id)
        held.scripts["tutor"] = [said("Here is C1.")]
        await again(client, material_id, "C1")
        await send(client, material_id, "Strong.")
        await client.post(QUIZ_START.format(material_id))
        held.release.clear()
        await answer(client, material_id, "My answer.")
        reading = await view(client, material_id)
        held.release.set()
        done = await settled(client, material_id)

    assert reading["quiz"]["reading"] is True
    assert results(reading) == ["Concept C3", "Concept C4"]
    assert results(done) == ["Concept C1", "Concept C2"]
    assert [c["state"] for c in done["quiz"]["results"]] == ["explained", "explained"]


async def test_while_suro_reads_a_quiz_answer_again_the_results_of_that_quiz_hide(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi("judge")
    held.release.set()
    async with open_client(empty_database, OutsideServices(held, clock, storage)) as client:
        material_id = await in_review(client, held)
        # The call on C1 breaks, and C2 is a gap.
        broken = ConnectionError("The network is down.")
        held.scripts |= {"judge": [broken, judged("probe"), judged()], "tutor": [said()]}
        await know(client, material_id, "O1")
        await take_quiz(client, material_id)
        await know(client, material_id, "O2")
        await take_quiz(client, material_id)
        await work(client, material_id, "Concept C2")
        await new_try(client, held, material_id, "probe")
        before = (await later(client, material_id)).json()
        held.release.clear()
        reading = (await client.post(READ_AGAIN.format(material_id))).json()
        held.release.set()
        done = await settled(client, material_id)

    assert results(before) == results(done) == ["Concept C1", "Concept C2"]
    assert before["quiz"]["suggestion"]["concept_id"] == concept_of(before, "C2")["id"]
    assert (reading["quiz"]["reading"], results(reading)) == (True, [])
    assert (workable(reading), reading["quiz"]["suggestion"]) == ([], None)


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
