"""What the note says on the language and the parts of a new question: see ADR 0021."""

import httpx
import pytest

from tests.assessment_support import assessed, new_try, quizzed_all
from tests.gap_support import explain, in_work, quizzed, tried, work
from tests.quiz_support import REFUSED
from tests.refusal_support import again
from tests.support import FixedClock, ScriptedAi
from tests.teaching_support import note_of, said, tutor_requests

RULE = "Write the new question in the language of your message"
EVERY_PART = (
    "The new question still asks for every part that is open, also one that the learner's message "
    "already gives."
)


def names_the_language_once(ai: ScriptedAi) -> None:
    assert note_of(tutor_requests(ai)[-1]).count(RULE) == 1


@pytest.mark.parametrize("name", ["Concept C1", "Concept C2"])
@pytest.mark.parametrize("verdict", ["probe", "reteach"])
@pytest.mark.parametrize("over", ["quiz", "final assessment"])
async def test_each_note_that_asks_for_the_question_of_a_new_try_names_its_language(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock, over: str, verdict: str, name: str
) -> None:
    # C1 has one question and C2 has two.
    if over == "quiz":
        material_id = await quizzed(client, ai)
    else:
        material_id = await quizzed_all(client, ai)
        await assessed(client, ai, clock, material_id, "reteach", "reteach", "reteach")
    await work(client, material_id, name)
    await new_try(client, ai, material_id, verdict)
    ai.scripts["tutor"] = [tried()]

    await explain(client, material_id, "All of it.")

    note = note_of(tutor_requests(ai)[-1])
    assert f"The {over} is over" in note
    assert ("The answers were on the way" in note) is (verdict == "probe")
    assert ("every part that is still open" in note) is (name == "Concept C2")
    names_the_language_once(ai)


async def test_the_note_for_a_question_in_place_of_an_unchecked_one_names_its_language(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_work(client, ai)
    await new_try(client, ai, material_id, REFUSED)
    ai.scripts["tutor"] = [tried(question="Another question?")]

    await again(client, material_id, "C1")

    names_the_language_once(ai)


async def test_the_note_after_the_last_try_names_no_language_for_a_question(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_work(client, ai)
    await new_try(client, ai, material_id, "reteach")
    await new_try(client, ai, material_id, "reteach", "All of it.")
    ai.scripts["tutor"] = [said("Here it is again.", asks=False)]

    await explain(client, material_id, None)

    note = note_of(tutor_requests(ai)[-1])
    assert "last try" in note
    assert RULE not in note


@pytest.mark.parametrize("name", ["Concept C1", "Concept C2"])
@pytest.mark.parametrize("text", ["All of it.", None])
async def test_only_a_note_after_a_message_says_that_the_question_still_asks_for_every_open_part(
    client: httpx.AsyncClient, ai: ScriptedAi, text: str | None, name: str
) -> None:
    # C1 has one question and C2 has two.
    material_id = await in_work(client, ai, name)
    ai.scripts["tutor"] = [tried()]

    await explain(client, material_id, text)

    assert (EVERY_PART in note_of(tutor_requests(ai)[-1])) is (text is not None)
    names_the_language_once(ai)
