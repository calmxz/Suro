import json

import httpx
import pytest
from sqlalchemy import select

from suro.database import Database
from suro.gap import gap, open_try
from suro.models import ConversationState, Learner
from suro.quiz import quiz
from suro.teaching import teaching
from suro.tutor import tutor
from tests.gap_support import (
    ALL_MOVE_ON,
    C1_HINT,
    EXPLAIN,
    GAP_ANSWERS,
    TRY_QUESTION,
    WORK,
    at_try_question,
    concept_ids,
    conversation,
    explain,
    in_work,
    later,
    quizzed,
    take_break,
    tried,
    work,
)
from tests.quiz_support import QUIZ_ANSWERS, QUIZ_START, answer, in_quiz, saved_answers, view
from tests.support import FixedClock, ScriptedAi
from tests.teaching_support import MESSAGES


async def test_after_a_quiz_with_gaps_the_learner_can_take_a_break(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai)
    asked = len(ai.requests)

    chosen = await take_break(client, material_id)

    shown = chosen.json()
    assert (chosen.status_code, shown["state"]) == (200, "on_break")
    assert shown["next"]["title"] == "Objective O2"
    assert [c["state"] for c in shown["quiz"]["results"]] == [
        "not_yet",
        "not_yet",
        "explained",
        "explained",
    ]
    assert len(ai.requests) == asked


async def test_a_break_is_refused_before_the_quiz_is_over(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_quiz(client, ai)
    await answer(client, material_id, "Cells make energy.")

    refused = await take_break(client, material_id)

    assert (refused.status_code, refused.json()["detail"]) == (409, gap.NOT_OVER)


async def test_the_learner_can_take_a_break_when_every_concept_is_explained(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai, ALL_MOVE_ON)

    chosen = await take_break(client, material_id)

    assert (chosen.status_code, chosen.json()["state"]) == (200, "on_break")
    assert chosen.json()["quiz"]["suggestion"] is None


async def test_work_on_a_gap_shows_what_was_missing_and_makes_no_ai_call(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai)
    asked = len(ai.requests)

    worked = await work(client, material_id, "Concept C1")

    shown = worked.json()
    ids = await concept_ids(client, material_id)
    assert (worked.status_code, shown["state"]) == (200, "gap_unclear")
    assert shown["gap"] == {
        "concept_id": ids["Concept C1"],
        "concept": "Concept C1",
        "try_number": 2,
        "missing": C1_HINT,
        "latest_try_right": False,
        "can_skip": True,
        "question_id": None,
        "question": None,
        "answered": False,
        "reading": False,
        "read_again_at": None,
        "can_read_again": False,
        "can_try_again": False,
    }
    assert {c["can_work"] for c in shown["quiz"]["results"]} == {False}
    assert len(ai.requests) == asked


async def test_the_learner_can_work_on_a_gap_after_a_break(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai)
    chosen = await take_break(client, material_id)

    worked = await work(client, material_id, "Concept C2")

    assert [c["can_work"] for c in chosen.json()["quiz"]["results"]] == [True, True, False, False]
    assert worked.json()["state"] == "gap_unclear"


@pytest.mark.parametrize("name", ["Concept C3", "Concept C5"])
async def test_work_on_a_concept_that_is_explained_or_of_an_objective_not_started_is_refused(
    client: httpx.AsyncClient, ai: ScriptedAi, name: str
) -> None:
    material_id = await quizzed(client, ai)

    refused = await work(client, material_id, name)

    assert (refused.status_code, refused.json()["detail"]) == (409, gap.CANNOT_TRY)


async def test_work_on_a_gap_is_refused_before_the_quiz(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_quiz(client, ai)
    ids = await concept_ids(client, material_id)

    refused = await client.post(WORK.format(material_id), json={"concept_id": ids["Concept C1"]})

    assert (refused.status_code, refused.json()["detail"]) == (409, gap.NOT_OVER)


async def test_work_on_a_second_gap_during_a_try_is_refused(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_work(client, ai)

    refused = await work(client, material_id, "Concept C2")

    assert (refused.status_code, refused.json()["detail"]) == (409, gap.NOT_NOW)


async def test_a_conversation_from_before_the_new_try_fields_cannot_work_on_a_gap(
    client: httpx.AsyncClient, ai: ScriptedAi, monkeypatch: pytest.MonkeyPatch
) -> None:
    old_schema = json.loads(json.dumps(tutor.SCHEMA))
    for name in ("new_try_question", "short_answer", "mastery_criterion"):
        del old_schema["properties"][name]
        old_schema["required"].remove(name)
    monkeypatch.setattr(tutor, "SCHEMA", old_schema)
    material_id = await quizzed(client, ai)
    monkeypatch.undo()

    refused = await work(client, material_id, "Concept C1")
    shown = await view(client, material_id)

    assert (refused.status_code, refused.json()["detail"]) == (409, gap.OLD_CONVERSATION)
    assert {c["can_work"] for c in shown["quiz"]["results"]} == {False}
    assert shown["quiz"]["suggestion"] == {"concept_id": None, "because": "cannot_ask"}
    assert shown["state"] == "results"


async def test_later_leaves_the_concept_and_its_open_question_shows_again_with_no_ai_call(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await at_try_question(client, ai)
    turns = len((await view(client, material_id))["turns"])

    left = await later(client, material_id)
    asked = len(ai.requests)
    again = await work(client, material_id, "Concept C1")

    assert (left.json()["state"], left.json()["gap"]) == ("results", None)
    shown = again.json()
    assert shown["state"] == "gap_question"
    assert (shown["gap"]["try_number"], shown["gap"]["answered"]) == (2, False)
    assert shown["turns"][turns:] == [{"role": "tutor", "text": TRY_QUESTION}]
    assert len(ai.requests) == asked


async def test_later_before_the_explanation_goes_back_to_the_results(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await in_work(client, ai)

    left = await later(client, material_id)

    assert left.json()["state"] == "results"
    saved = await conversation(empty_database)
    assert (saved.state, saved.gap_concept_id) == ("quiz", None)


async def test_later_with_no_concept_in_work_is_refused(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai)

    refused = await later(client, material_id)

    assert (refused.status_code, refused.json()["detail"]) == (409, gap.NOT_IN_A_TRY)


async def test_later_while_a_tutor_reply_holds_the_step_is_refused(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await in_work(client, ai)
    async with empty_database.transaction() as db:
        (await db.scalars(select(Learner))).one().step_started_at = clock.now()

    busy = await later(client, material_id)

    assert (busy.status_code, busy.json()["detail"]) == (409, teaching.BUSY)


@pytest.mark.parametrize("state", ["gap_unclear", "gap_question", "on_break"])
async def test_a_message_to_the_tutor_after_the_quiz_is_refused_with_words_for_the_state(
    client: httpx.AsyncClient, ai: ScriptedAi, state: ConversationState
) -> None:
    material_id = await quizzed(client, ai)
    if state == "on_break":
        await take_break(client, material_id)
    else:
        await work(client, material_id, "Concept C1")
    if state == "gap_question":
        ai.scripts["tutor"] = [tried()]
        await explain(client, material_id, None)
    asked = len(ai.requests)

    refused = await client.post(MESSAGES.format(material_id), json={"text": "Hello."})

    assert (refused.status_code, refused.json()["detail"]) == (
        409,
        teaching.NO_MESSAGE_NOW[state],
    )
    assert len(ai.requests) == asked


async def test_a_start_of_the_quiz_after_it_is_over_says_that_it_started(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_work(client, ai)

    again = await client.post(QUIZ_START.format(material_id))

    assert (again.status_code, again.json()["detail"]) == (409, quiz.STARTED)


async def test_an_answer_to_the_quiz_after_it_is_over_says_that_it_is_over(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_work(client, ai)
    ids = await concept_ids(client, material_id)

    refused = await client.post(
        QUIZ_ANSWERS.format(material_id), json={"question_id": ids["Concept C1"], "text": "A."}
    )

    assert (refused.status_code, refused.json()["detail"]) == (409, quiz.QUIZ_OVER)


@pytest.mark.parametrize("before", ["on_break", "gap_unclear"])
async def test_a_break_during_a_break_or_the_work_on_a_concept_is_refused(
    client: httpx.AsyncClient, ai: ScriptedAi, before: str
) -> None:
    material_id = await quizzed(client, ai)
    if before == "on_break":
        await take_break(client, material_id)
    else:
        await work(client, material_id, "Concept C1")

    refused = await take_break(client, material_id)

    assert (refused.status_code, refused.json()["detail"]) == (409, gap.CHOSEN)


async def test_what_is_unclear_about_one_concept_is_not_taken_for_another(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_work(client, ai, "Concept C1")
    shown_in_the_old_tab = (await view(client, material_id))["gap"]["concept_id"]
    await later(client, material_id)
    await work(client, material_id, "Concept C2")
    asked = len(ai.requests)

    refused = await client.post(
        EXPLAIN.format(material_id),
        json={"concept_id": shown_in_the_old_tab, "text": "Why food?"},
    )

    assert (refused.status_code, refused.json()["detail"]) == (409, gap.OTHER_CONCEPT)
    assert len(ai.requests) == asked
    assert (await view(client, material_id))["gap"]["concept"] == "Concept C2"


async def test_an_answer_to_one_question_of_a_try_is_not_taken_for_another(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await at_try_question(client, ai, "Concept C1")
    shown_in_the_old_tab = (await view(client, material_id))["gap"]["question_id"]
    await later(client, material_id)
    await work(client, material_id, "Concept C2")
    await explain(client, material_id, None)

    refused = await client.post(
        GAP_ANSWERS.format(material_id),
        json={"question_id": shown_in_the_old_tab, "text": "It makes less."},
    )

    assert (refused.status_code, refused.json()["detail"]) == (409, open_try.OTHER_QUESTION)
    assert [a for a in await saved_answers(empty_database) if a.try_question_id is not None] == []
