"""One new try for every question of the concept that is still open: see ADR 0034."""

import json
from datetime import timedelta
from typing import Any

import httpx
import pytest

from suro.database import Database
from tests.assessment_support import assessed, new_try, quizzed_all
from tests.gap_support import (
    C2_REASON,
    C2_SECOND_REASON,
    answer_try,
    at_try_question,
    count_for_the_first_only,
    explain,
    in_work,
    later,
    quizzed,
    tried,
    try_questions,
    work,
)
from tests.quiz_support import REFUSED, judged, settled
from tests.refusal_support import again, concept_of
from tests.support import FixedClock, ScriptedAi
from tests.teaching_support import note_of, tutor_requests


def shown_on(shown: dict[str, Any], name: str) -> tuple[str, int, int]:
    concept = concept_of(shown, name)
    return concept["state"], concept["move_ons"], concept["tries"]


async def test_a_move_on_at_the_second_try_closes_both_open_quiz_questions(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_work(client, ai, "Concept C2")

    shown = await new_try(client, ai, material_id, "move_on")

    assert shown_on(shown, "C2") == ("explained", 2, 2)


@pytest.mark.parametrize("second", ["probe", "reteach"])
async def test_a_move_on_at_the_third_try_closes_both_open_quiz_questions(
    client: httpx.AsyncClient, ai: ScriptedAi, second: str
) -> None:
    material_id = await in_work(client, ai, "Concept C2")
    between = await new_try(client, ai, material_id, second)
    assert (between["state"], between["gap"]["try_number"]) == ("gap_unclear", 3)
    assert shown_on(between, "C2") == ("not_yet", 0, 2)

    shown = await new_try(client, ai, material_id, "move_on", "All of it.")

    assert shown_on(shown, "C2") == ("explained", 2, 3)


@pytest.mark.parametrize("before", [[], ["probe"], ["reteach"]])
async def test_a_move_on_after_the_final_assessment_closes_both_questions_of_a_procedure(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock, before: list[str]
) -> None:
    material_id = await quizzed_all(client, ai)
    await assessed(client, ai, clock, material_id, "move_on", "reteach", "reteach")
    await work(client, material_id, "Concept C2")
    for verdict in before:
        await new_try(client, ai, material_id, verdict)

    shown = await new_try(client, ai, material_id, "move_on", "All of it.")

    assert shown_on(shown, "C2") == ("explained", 2, 2 + len(before))
    assert shown["assessment"]["complete"] is True


@pytest.mark.parametrize("verdict", ["probe", "reteach"])
async def test_a_question_with_a_move_on_keeps_it_when_a_later_try_gets_none(
    client: httpx.AsyncClient, ai: ScriptedAi, verdict: str
) -> None:
    verdicts = [judged(), judged(), judged("probe"), *[judged()] * 4]
    material_id = await quizzed(client, ai, verdicts)
    await work(client, material_id, "Concept C2")

    shown = await new_try(client, ai, material_id, verdict)

    assert shown_on(shown, "C2") == ("not_yet", 1, 2)


async def test_a_new_question_after_a_refused_verdict_covers_the_same_two_questions(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await in_work(client, ai, "Concept C2")
    await new_try(client, ai, material_id, REFUSED)
    ai.scripts["tutor"] = [tried(question="Another question?")]

    await again(client, material_id, "C2")

    first, second = await try_questions(empty_database)
    assert (first.try_number, second.try_number) == (2, 2)
    assert len(second.quiz_question_ids) == 2
    assert second.quiz_question_ids == first.quiz_question_ids
    assert "each part that this question asks for" in note_of(tutor_requests(ai)[-1])
    ai.scripts["judge"] = [judged()]
    await answer_try(client, material_id, "My answer.")
    assert shown_on(await settled(client, material_id), "C2") == ("explained", 2, 2)


async def test_after_the_final_assessment_a_refused_answer_for_two_questions_is_one_answer(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai)
    await assessed(client, ai, clock, material_id, "move_on", "reteach", "reteach")
    await work(client, material_id, "Concept C2")
    await new_try(client, ai, material_id, REFUSED)
    left = (await later(client, material_id)).json()

    assert concept_of(left, "C2")["unchecked_answers"] == 1
    ai.scripts["tutor"] = [tried(question="Another question?")]
    await again(client, material_id, "C2")
    first, second = await try_questions(empty_database)
    assert len(second.assessment_question_ids) == 2
    assert second.assessment_question_ids == first.assessment_question_ids
    ai.scripts["judge"] = [judged()]
    await answer_try(client, material_id, "My answer.")
    shown = await settled(client, material_id)
    assert shown_on(shown, "C2") == ("explained", 2, 2)
    assert shown["assessment"]["complete"] is True


@pytest.mark.parametrize("answered", [False, True])
async def test_a_new_question_from_before_the_change_counts_for_its_one_question(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, answered: bool
) -> None:
    material_id = await at_try_question(client, ai, "Concept C2")
    await count_for_the_first_only(empty_database)
    if answered:
        # The judge gave no verdict yet, so the new question takes the place of the old one.
        ai.scripts["judge"] = [REFUSED]
        await answer_try(client, material_id, "Hm.")
        await settled(client, material_id)
        ai.scripts["tutor"] = [tried(question="Another question?")]
        await again(client, material_id, "C2")
    ai.scripts["judge"] = [judged()]

    await answer_try(client, material_id, "My answer.")
    shown = await settled(client, material_id)

    assert shown_on(shown, "C2") == ("not_yet", 1, 2)
    # The next try is for the other one.
    await work(client, material_id, "Concept C2")
    assert shown_on(await new_try(client, ai, material_id, "move_on"), "C2") == ("explained", 2, 3)


async def test_the_note_asks_for_each_missing_part_of_two_open_questions(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_work(client, ai, "Concept C2")
    ai.scripts["tutor"] = [tried()]

    await explain(client, material_id, None)

    note = note_of(tutor_requests(ai)[-1])
    assert note.count("Question 1 on C2?") == note.count("Question 2 on C2?") == 1
    assert json.dumps(C2_REASON) in note
    assert json.dumps(C2_SECOND_REASON) in note
    assert "ask for each missing part" in note
    # No later sentence of the note speaks of one part only.
    assert "that missing part" not in note
    assert "the part that was missing" not in note


async def test_after_probes_on_two_questions_the_note_asks_for_each_missing_part(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    verdicts = [judged(), judged("probe", "One."), judged("probe", "Two."), *[judged()] * 4]
    material_id = await quizzed(client, ai, verdicts)
    await work(client, material_id, "Concept C2")
    ai.scripts["tutor"] = [tried()]

    await explain(client, material_id, None)

    note = note_of(tutor_requests(ai)[-1])
    assert "one new question that asks for each of those missing parts" in note
    assert "that missing part" not in note


@pytest.mark.parametrize("name", ["Concept C1", "Concept C2"])
async def test_the_note_of_a_new_try_asks_for_another_kind_of_case(
    client: httpx.AsyncClient, ai: ScriptedAi, name: str
) -> None:
    material_id = await in_work(client, ai, name)
    ai.scripts["tutor"] = [tried()]

    await explain(client, material_id, None)

    assert "a different kind of case than the earlier questions" in note_of(tutor_requests(ai)[-1])


async def test_the_note_of_one_open_question_does_not_speak_of_several_parts(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_work(client, ai, "Concept C1")
    ai.scripts["tutor"] = [tried()]

    await explain(client, material_id, None)

    assert "each missing part" not in note_of(tutor_requests(ai)[-1])


@pytest.mark.parametrize("by_assessment", [False, True])
async def test_the_tutor_gets_the_reason_of_one_answer_for_two_questions_once(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock, by_assessment: bool
) -> None:
    if by_assessment:
        material_id = await quizzed_all(client, ai)
        await assessed(client, ai, clock, material_id, "move_on", "reteach", "reteach")
        await work(client, material_id, "Concept C2")
    else:
        material_id = await in_work(client, ai, "Concept C2")
    await new_try(client, ai, material_id, "reteach")
    ai.scripts["tutor"] = [tried()]

    await explain(client, material_id, "All of it.")

    assert note_of(tutor_requests(ai)[-1]).count("The try reason of a reteach.") == 1


@pytest.mark.parametrize("by_assessment", [False, True])
async def test_after_a_pause_the_handoff_gives_the_reason_of_one_answer_for_two_questions_once(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock, by_assessment: bool
) -> None:
    if by_assessment:
        material_id = await quizzed_all(client, ai)
        await assessed(client, ai, clock, material_id, "move_on", "reteach", "reteach")
        await work(client, material_id, "Concept C2")
    else:
        material_id = await in_work(client, ai, "Concept C2")
    await new_try(client, ai, material_id, "reteach")
    clock.time += timedelta(hours=1)
    ai.scripts["tutor"] = [tried()]

    await explain(client, material_id, "All of it.")

    handoff = tutor_requests(ai)[-1].messages[0]["content"][-1]["text"]
    assert "The learner comes back after a pause." in handoff
    assert handoff.count("The try reason of a reteach.") == 1
