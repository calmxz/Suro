"""The note of a new try names the earlier questions, so that the tutor avoids their cases."""

from datetime import timedelta

import httpx

from tests.assessment_support import answer_on, ask_check, assessed, new_try, quizzed_all
from tests.gap_support import at_try_question, explain, in_work, quizzed, tried, work
from tests.quiz_support import judged
from tests.support import FixedClock, ScriptedAi
from tests.teaching_support import events, note_of, tutor_requests

EARLIER = "The other earlier questions on the concept"


async def note_of_next_try(
    client: httpx.AsyncClient, ai: ScriptedAi, material_id: int, text: str | None = None
) -> str:
    ai.scripts["tutor"] = [tried()]
    await explain(client, material_id, text)
    return note_of(tutor_requests(ai)[-1])


def earlier_in(note: str) -> str:
    """The lines of the earlier questions, without the open ones above them."""
    return note.split(EARLIER, 1)[1].split("\nThe answers were", 1)[0].split("\nExplain only", 1)[0]


async def test_after_a_pause_the_note_names_a_question_with_a_move_on(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    verdicts = [judged(), judged(), judged("probe"), *[judged()] * 4]
    material_id = await quizzed(client, ai, verdicts)
    clock.time += timedelta(hours=1)
    await work(client, material_id, "Concept C2")

    note = await note_of_next_try(client, ai, material_id)

    assert '- "Question 1 on C2?"' in earlier_in(note)
    # The open question is in the note already, and other concepts do not count.
    assert note.count("Question 2 on C2?") == 1
    assert "on C1?" not in note
    assert "on C4?" not in note


async def test_the_note_of_the_third_try_names_the_quiz_questions_as_earlier_ones(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_work(client, ai, "Concept C2")
    await new_try(client, ai, material_id, "probe")

    note = await note_of_next_try(client, ai, material_id, "All of it.")

    listed = earlier_in(note)
    assert '- "Question 1 on C2?"\n- "Question 2 on C2?"' in listed
    assert "never add a part to the new question" in listed


async def test_after_a_new_check_the_note_names_the_questions_of_each_part_of_the_session(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai)
    await assessed(client, ai, clock, material_id, "reteach")
    await work(client, material_id, "Concept C1")
    await new_try(client, ai, material_id, "move_on")
    clock.time += timedelta(minutes=1)
    checked = events(await ask_check(client, material_id, "C1"))[-1]["teaching"]
    await answer_on(client, ai, material_id, checked, "reteach")
    clock.time += timedelta(minutes=1)
    await work(client, material_id, "Concept C1")

    note = await note_of_next_try(client, ai, material_id)

    listed = earlier_in(note)
    assert "Question 1 on C1?" in listed
    assert "New use question 1 on C1?" in listed
    assert "A cell has no food for a day." in listed
    assert "New use question 2 on C1?" not in listed
    assert note.count("New use question 2 on C1?") == 1


async def test_the_note_names_no_earlier_question_when_the_only_one_is_open(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    await at_try_question(client, ai, "Concept C1")

    assert EARLIER not in note_of(tutor_requests(ai)[-1])
