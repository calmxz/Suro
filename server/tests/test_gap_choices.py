import json

import httpx
import pytest
from sqlalchemy import select

from suro import gap, quiz, teaching, tutor
from suro.database import Database
from suro.models import Learner
from tests.gap_support import (
    ALL_MOVE_ON,
    C1_HINT,
    CHOICE,
    LATER,
    TRY_QUESTION,
    WORK,
    at_try_question,
    concept_ids,
    conversation,
    explain,
    quizzed,
    tried,
    work,
)
from tests.quiz_support import QUIZ_ANSWERS, QUIZ_START, answer, in_quiz, view
from tests.support import FixedClock, ScriptedAi
from tests.teaching_support import MESSAGES


@pytest.mark.parametrize(("choice", "state"), [("go_on", "went_on"), ("break", "on_break")])
async def test_after_a_quiz_with_gaps_the_learner_can_go_on_or_take_a_break(
    client: httpx.AsyncClient, ai: ScriptedAi, choice: str, state: str
) -> None:
    material_id = await quizzed(client, ai)
    asked = len(ai.requests)

    chosen = await client.post(CHOICE.format(material_id), json={"choice": choice})

    shown = chosen.json()
    assert (chosen.status_code, shown["state"]) == (200, state)
    assert [c["state"] for c in shown["quiz"]["results"]] == [
        "not_yet",
        "not_yet",
        "explained",
        "explained",
    ]
    assert len(ai.requests) == asked


async def test_the_choice_after_the_quiz_is_refused_before_the_quiz_is_over(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_quiz(client, ai)
    await answer(client, material_id, "Cells make energy.")

    refused = await client.post(CHOICE.format(material_id), json={"choice": "go_on"})

    assert (refused.status_code, refused.json()["detail"]) == (409, gap.NOT_OVER)


async def test_the_choice_after_the_quiz_is_refused_when_every_concept_is_explained(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai, ALL_MOVE_ON)

    refused = await client.post(CHOICE.format(material_id), json={"choice": "break"})

    assert (refused.status_code, refused.json()["detail"]) == (409, gap.ALL_EXPLAINED)
    assert (await view(client, material_id))["quiz"]["suggestion"] is None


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
        "can_skip": True,
        "answered": False,
    }
    assert {c["can_work"] for c in shown["quiz"]["results"]} == {False}
    assert len(ai.requests) == asked


@pytest.mark.parametrize("state", ["went_on", "on_break"])
async def test_the_learner_can_work_on_a_gap_after_going_on_or_a_break(
    client: httpx.AsyncClient, ai: ScriptedAi, state: str
) -> None:
    material_id = await quizzed(client, ai)
    choice = "go_on" if state == "went_on" else "break"
    chosen = await client.post(CHOICE.format(material_id), json={"choice": choice})

    worked = await work(client, material_id, "Concept C2")

    assert [c["can_work"] for c in chosen.json()["quiz"]["results"]] == [True, True, False, False]
    assert worked.json()["state"] == "gap_unclear"


@pytest.mark.parametrize("name", ["Concept C3", "Concept C5"])
async def test_work_on_a_concept_that_is_explained_or_of_another_objective_is_refused(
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
    material_id = await quizzed(client, ai)
    await work(client, material_id, "Concept C1")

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
    turns = len(await saved_turns_of(client, material_id))

    left = await client.post(LATER.format(material_id))
    asked = len(ai.requests)
    again = await work(client, material_id, "Concept C1")

    assert (left.json()["state"], left.json()["gap"]) == ("results", None)
    shown = again.json()
    assert shown["state"] == "gap_question"
    assert (shown["gap"]["try_number"], shown["gap"]["answered"]) == (2, False)
    assert shown["turns"][turns:] == [{"role": "tutor", "text": TRY_QUESTION}]
    assert len(ai.requests) == asked


async def saved_turns_of(client: httpx.AsyncClient, material_id: int) -> list:
    return (await view(client, material_id))["turns"]


async def test_later_before_the_explanation_goes_back_to_the_results(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai)
    await work(client, material_id, "Concept C1")

    left = await client.post(LATER.format(material_id))

    assert left.json()["state"] == "results"
    saved = await conversation(empty_database)
    assert (saved.state, saved.gap_concept_id) == ("quiz", None)


async def test_later_with_no_concept_in_work_is_refused(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai)

    refused = await client.post(LATER.format(material_id))

    assert (refused.status_code, refused.json()["detail"]) == (409, gap.NOT_IN_A_TRY)


async def test_later_while_a_tutor_reply_holds_the_step_is_refused(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed(client, ai)
    await work(client, material_id, "Concept C1")
    async with empty_database.transaction() as db:
        (await db.scalars(select(Learner))).one().step_started_at = clock.now()

    busy = await client.post(LATER.format(material_id))

    assert (busy.status_code, busy.json()["detail"]) == (409, teaching.BUSY)


@pytest.mark.parametrize("state", ["gap_unclear", "gap_question", "went_on"])
async def test_a_message_to_the_tutor_after_the_quiz_is_refused_with_words_for_the_state(
    client: httpx.AsyncClient, ai: ScriptedAi, state: str
) -> None:
    material_id = await quizzed(client, ai)
    if state == "went_on":
        await client.post(CHOICE.format(material_id), json={"choice": "go_on"})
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
    material_id = await quizzed(client, ai)
    await work(client, material_id, "Concept C1")

    again = await client.post(QUIZ_START.format(material_id))

    assert (again.status_code, again.json()["detail"]) == (409, quiz.STARTED)


async def test_an_answer_to_the_quiz_after_it_is_over_says_that_it_is_over(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai)
    await work(client, material_id, "Concept C1")
    ids = await concept_ids(client, material_id)

    refused = await client.post(
        QUIZ_ANSWERS.format(material_id), json={"question_id": ids["Concept C1"], "text": "A."}
    )

    assert (refused.status_code, refused.json()["detail"]) == (409, quiz.QUIZ_OVER)


@pytest.mark.parametrize("before", ["went_on", "gap_unclear"])
async def test_a_second_choice_after_the_quiz_says_that_the_choice_is_made(
    client: httpx.AsyncClient, ai: ScriptedAi, before: str
) -> None:
    material_id = await quizzed(client, ai)
    if before == "went_on":
        await client.post(CHOICE.format(material_id), json={"choice": "go_on"})
    else:
        await work(client, material_id, "Concept C1")

    refused = await client.post(CHOICE.format(material_id), json={"choice": "break"})

    assert (refused.status_code, refused.json()["detail"]) == (409, gap.CHOSEN)
