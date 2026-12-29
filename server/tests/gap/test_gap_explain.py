import json

import httpx
import pytest
from sqlalchemy import select

from suro.database import Database
from suro.gap import gap
from suro.material.split import CRITERION_RULE
from suro.models import Learner, QuizQuestion, TutorConversation
from suro.tutor import tutor
from tests.gap_support import (
    C1_REASON,
    C2_REASON,
    C2_SECOND_REASON,
    TRY_ANSWER,
    TRY_CRITERION,
    TRY_QUESTION,
    answer_try,
    ask_explanation,
    at_try_question,
    conversation,
    explain,
    in_work,
    quizzed,
    tried,
    try_questions,
    work,
)
from tests.quiz_support import judged, settled, view
from tests.support import ScriptedAi
from tests.teaching_support import note_of, said, saved_turns, tutor_requests


async def test_a_skip_sends_the_tutor_the_full_reasons_and_asks_for_an_applied_question(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_work(client, ai, "Concept C2")
    ai.scripts["tutor"] = [tried()]
    asked = len(tutor_requests(ai))

    await explain(client, material_id, None)

    [request] = tutor_requests(ai)[asked:]
    # The skip adds no words of the learner: the turn holds only code's note.
    [note] = request.messages[-1]["content"]
    text = note["text"]
    assert text == note_of(request)
    assert text.startswith('Suro: The quiz is over, and the learner works again on the concept "')
    assert "try 2 of 3" in text
    assert "The learner chose not to say what is unclear." in text
    # The tutor gets the judge's full reason on each question with no move on.
    assert json.dumps(C2_REASON) in text
    assert json.dumps(C2_SECOND_REASON) in text
    assert C1_REASON not in text
    assert "in a different way than before" in text
    assert "Do not repeat the objective." in text
    assert "asks the learner to apply the idea" in text
    assert "new_try_question" in text


async def test_the_question_of_a_new_try_gets_the_rule_for_a_criterion(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_work(client, ai)
    ai.scripts["tutor"] = [tried()]

    await explain(client, material_id, None)

    assert CRITERION_RULE in note_of(tutor_requests(ai)[-1])


async def test_what_the_learner_says_is_unclear_goes_to_the_tutor_as_the_learners_words(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_work(client, ai)
    ai.scripts["tutor"] = [tried()]
    asked = len(tutor_requests(ai))

    await explain(client, material_id, "I do not see where the energy comes from.")

    [request] = tutor_requests(ai)[asked:]
    said, note = request.messages[-1]["content"]
    assert said == tutor.learner_said("I do not see where the energy comes from.")
    assert "The learner's message above says what is unclear to them." in note["text"]
    # The learner's words must not steer the question that the judge then trusts.
    assert (
        "it never changes the question, its short answer, or the mastery criterion" in note["text"]
    )
    shown = await view(client, material_id)
    assert shown["turns"][-2] == {
        "role": "learner",
        "text": "I do not see where the energy comes from.",
    }


async def test_the_new_question_counts_for_each_quiz_question_with_no_move_on(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await in_work(client, ai, "Concept C2")
    ai.scripts["tutor"] = [tried("Food is fuel.")]

    replied = await explain(client, material_id, None)

    [saved] = await try_questions(empty_database)
    async with empty_database.transaction() as db:
        counted = [(await db.get_one(QuizQuestion, i)).question for i in saved.quiz_question_ids]
    assert counted == ["Question 1 on C2?", "Question 2 on C2?"]
    assert (saved.try_number, saved.question) == (2, TRY_QUESTION)
    assert (saved.short_answer, saved.mastery_criterion) == (TRY_ANSWER, TRY_CRITERION)
    shown = await view(client, material_id)
    assert replied[-1] == {"type": "replied", "teaching": shown}
    assert shown["turns"][-1] == {"role": "tutor", "text": f"Food is fuel.\n\n{TRY_QUESTION}"}
    assert (shown["state"], shown["gap"]["try_number"], shown["gap"]["answered"]) == (
        "gap_question",
        2,
        False,
    )


async def test_a_reply_on_a_gap_leaves_codes_record_of_the_teaching_as_it_was(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await in_work(client, ai)
    before = await conversation(empty_database)
    # A rating and a practice question that the teaching would count.
    ai.scripts["tutor"] = [
        said("Food.", "strong", new_try=(TRY_QUESTION, TRY_ANSWER, TRY_CRITERION))
    ]

    await explain(client, material_id, None)

    after = await conversation(empty_database)
    record = ("concept_position", "strong_in_row", "practice_open", "offered_quiz")
    assert [getattr(after, name) for name in record] == [getattr(before, name) for name in record]
    assert after.state == "gap_question"


@pytest.mark.parametrize(
    "missing",
    ["new_try_question", "short_answer", "mastery_criterion"],
)
async def test_a_reply_with_no_new_question_short_answer_or_criterion_saves_nothing(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, missing: str
) -> None:
    material_id = await in_work(client, ai)
    fields = {
        "new_try_question": TRY_QUESTION,
        "short_answer": TRY_ANSWER,
        "mastery_criterion": TRY_CRITERION,
    }
    fields[missing] = " "
    new_try = (fields["new_try_question"], fields["short_answer"], fields["mastery_criterion"])
    ai.scripts["tutor"] = [said("Food.", asks=False, new_try=new_try), tried()]
    turns = len(await saved_turns(empty_database))

    failed = await explain(client, material_id, None)
    again = await explain(client, material_id, None)

    assert failed[-1]["type"] == "failed"
    assert again[-1]["type"] == "replied"
    assert len(await saved_turns(empty_database)) == turns + 2
    assert len(await try_questions(empty_database)) == 1


async def test_a_skip_after_a_second_try_with_no_move_on_is_refused(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await at_try_question(client, ai)
    ai.scripts["judge"] = [judged("probe", "Not yet.")]
    await answer_try(client, material_id, "It stops.")
    await settled(client, material_id)
    asked = len(ai.requests)

    refused = await ask_explanation(client, material_id, None)
    shown = await view(client, material_id)

    assert (refused.status_code, refused.json()["detail"]) == (409, gap.NO_SKIP)
    assert (shown["gap"]["try_number"], shown["gap"]["can_skip"]) == (3, False)
    assert len(ai.requests) == asked


async def test_an_empty_text_of_what_is_unclear_is_refused_before_any_ai_call(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_work(client, ai)
    asked = len(ai.requests)

    refused = await ask_explanation(client, material_id, "  ")

    assert refused.status_code == 400
    assert len(ai.requests) == asked


async def test_an_explanation_with_no_concept_in_work_is_refused(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai)

    refused = await ask_explanation(client, material_id, None)

    assert (refused.status_code, refused.json()["detail"]) == (409, gap.NOT_WAITING)


async def test_the_step_of_an_explanation_ends_with_its_reply(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await in_work(client, ai)
    ai.scripts["tutor"] = [tried()]

    await explain(client, material_id, None)

    async with empty_database.transaction() as db:
        learner = (await db.scalars(select(Learner))).one()
        saved = (await db.scalars(select(TutorConversation))).one()
    assert learner.step_started_at is None
    assert saved.gap_concept_id is not None


async def test_after_probes_only_the_note_asks_for_a_short_explanation_of_the_missing_part(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai)
    # C1 has a probe only.
    await work(client, material_id, "Concept C1")
    ai.scripts["tutor"] = [tried()]
    asked = len(tutor_requests(ai))

    await explain(client, material_id, None)

    note = note_of(tutor_requests(ai)[asked])
    assert (
        'Explain only the part of "Concept C1" that was missing, in a few short sentences.' in note
    )
    assert "one new question on that missing part, which asks the learner to apply it" in note
    assert "in a different way than before" not in note
