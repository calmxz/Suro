import json
from datetime import timedelta

import httpx
import pytest

from suro import gap
from suro.database import Database
from suro.models import QuizQuestion
from tests.gap_support import (
    EXPLAIN,
    TRY_QUESTION,
    answer_try,
    at_try_question,
    explain,
    in_work,
    later,
    tried,
    try_questions,
    work,
)
from tests.quiz_support import judged, settled, view
from tests.support import FixedClock, ScriptedAi
from tests.teaching_support import note_of, said, tutor_requests

THIRD_QUESTION = "Why does a cell need food?"


async def at_last(client: httpx.AsyncClient, ai: ScriptedAi, name: str = "Concept C1") -> int:
    """A material whose learner had three tries on the concept, each with no move on."""
    material_id = await at_try_question(client, ai, name)
    ai.scripts["judge"] = [judged("probe", "Not yet."), judged("reteach", "Wrong.")]
    await answer_try(client, material_id, "It stops.")
    await settled(client, material_id)
    ai.scripts["tutor"] = [tried(question=THIRD_QUESTION)]
    await explain(client, material_id, "Why food?")
    await answer_try(client, material_id, "Light.")
    last = await settled(client, material_id)
    assert (last["state"], last["gap"]["try_number"]) == ("gap_last", 3)
    return material_id


async def test_the_note_of_a_new_try_names_the_question_that_the_latest_answer_answered(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await at_try_question(client, ai)
    ai.scripts["judge"] = [judged("probe", "Not yet.")]
    await answer_try(client, material_id, "It stops.")
    await settled(client, material_id)
    ai.scripts["tutor"] = [tried(question=THIRD_QUESTION)]
    asked = len(tutor_requests(ai))

    await explain(client, material_id, "Why food?")

    note = note_of(tutor_requests(ai)[asked])
    assert json.dumps(TRY_QUESTION) in note
    assert "Question 1 on C1?" not in note


async def test_after_a_pause_the_handoff_quotes_every_new_explanation_of_the_concept(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await at_last(client, ai)
    clock.time += timedelta(hours=1)

    await explain(client, material_id, None)

    text = tutor_requests(ai)[-1].messages[0]["content"][-1]["text"]
    quoted = [json.loads(line) for line in text.splitlines() if line.startswith('{"')]
    # From the first new explanation, and no message before it.
    assert quoted == [
        {"tutor_message": f"Think of food as fuel.\n\n{TRY_QUESTION}"},
        {"learner_message": "It stops."},
        {"learner_message": "Why food?"},
        {"tutor_message": f"Think of food as fuel.\n\n{THIRD_QUESTION}"},
        {"learner_message": "Light."},
    ]


# The second one has a NUL, which Suro takes out before it saves the question.
@pytest.mark.parametrize("question", [TRY_QUESTION, "Why does\x00 a cell need food?"])
async def test_the_handoff_goes_back_to_the_first_of_two_explanations_with_the_same_question(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock, question: str
) -> None:
    material_id = await in_work(client, ai)
    ai.scripts["judge"] = [judged("reteach", "Wrong.")]
    ai.scripts["tutor"] = [tried("The first way.", question), tried("The second way.", question)]
    for _ in range(2):
        await explain(client, material_id, "Why food?")
        await answer_try(client, material_id, "Light.")
        await settled(client, material_id)
    clock.time += timedelta(hours=1)

    await explain(client, material_id, None)

    text = tutor_requests(ai)[-1].messages[0]["content"][-1]["text"]
    assert "The first way." in text


async def test_after_a_third_try_with_no_move_on_the_tutor_teaches_the_concept_again_in_full(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await at_last(client, ai)
    ai.scripts["tutor"] = [said("Here it is again.", asks=False)]
    asked = len(tutor_requests(ai))

    replied = await explain(client, material_id, None)

    note = note_of(tutor_requests(ai)[asked])
    assert json.dumps(THIRD_QUESTION) in note
    assert "stays open for now, after 3 tries" in note
    assert "with no blame" in note
    assert "Ask no question" in note
    assert replied[-1]["type"] == "replied"
    assert replied[-1]["teaching"]["state"] == "results"
    assert replied[-1]["teaching"]["turns"][-1]["text"] == "Here it is again."


async def test_the_full_teaching_after_the_last_try_takes_no_message(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await at_last(client, ai)

    refused = await client.post(EXPLAIN.format(material_id), json={"text": "More."})

    assert (refused.status_code, refused.json()["detail"]) == (409, gap.NO_MESSAGE)


async def test_a_concept_with_no_try_left_is_never_the_suggestion(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await at_last(client, ai)
    ai.scripts["tutor"] = [said("Here it is again.", asks=False)]
    await explain(client, material_id, None)

    shown = await view(client, material_id)

    first, second, *_ = shown["quiz"]["results"]
    assert (first["state"], first["tries"]) == ("not_yet", 3)
    assert shown["quiz"]["suggestion"] == {"concept_id": second["id"], "because": "first"}


async def test_work_on_a_concept_with_no_try_left_opens_the_full_teaching_with_no_ai_call(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await at_last(client, ai)
    left = await later(client, material_id)
    asked = len(ai.requests)

    worked = await work(client, material_id, "Concept C1")

    assert left.json()["quiz"]["results"][0]["can_work"] is True
    shown = worked.json()
    assert (shown["state"], shown["gap"]["try_number"], shown["gap"]["can_skip"]) == (
        "gap_last",
        3,
        False,
    )
    assert len(ai.requests) == asked


async def test_after_a_second_try_with_no_move_on_the_third_counts_for_the_same_question(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    # C2 has two questions with no move on. The second try counts for the first one.
    material_id = await at_last(client, ai, "Concept C2")
    await later(client, material_id)

    worked = await work(client, material_id, "Concept C2")

    second, third = await try_questions(empty_database)
    async with empty_database.transaction() as db:
        counted = {
            (await db.get_one(QuizQuestion, q.quiz_question_id)).question for q in (second, third)
        }
    assert counted == {"Question 1 on C2?"}
    # The second question gets no new try: only the full teaching.
    assert worked.json()["state"] == "gap_last"
