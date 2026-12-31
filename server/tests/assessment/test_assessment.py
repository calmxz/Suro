"""The final assessment: when it opens, what it asks, and what its answers decide."""

from datetime import timedelta
from typing import Any

import httpx
import pytest

from suro.assessment import assessment
from suro.database import Database
from suro.models import MasteryRecord
from tests.assessment_support import (
    O1_ASKS,
    O2_ASKS,
    SPLIT,
    answer_on,
    ask_start,
    concepts_asked,
    once_read,
    quizzed_all,
    reply_to,
    start,
    take_part,
    writer_requests,
    writer_text,
    written,
)
from tests.gap_support import explain, later, tried, work
from tests.objective_support import know, take_quiz
from tests.quiz_support import judged, view
from tests.refusal_support import concept_of
from tests.review_support import in_review, remove
from tests.support import FixedClock, ScriptedAi, concept, objective, split_json
from tests.teaching_support import (
    MESSAGES,
    handoff,
    rows,
    said,
    send,
    start_ended,
    tutor_requests,
)


def explained(shown: dict[str, Any]) -> dict[str, str]:
    return {c["name"][-2:]: c["state"] for o in shown["objectives"] for c in o["concepts"]}


async def sessions(client: httpx.AsyncClient) -> list[bool]:
    return [session["complete"] for session in (await client.get("/api/materials")).json()]


async def test_the_final_assessment_opens_only_after_every_quiz_and_names_each_open_gap(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["question_writer"] = [written(O1_ASKS)]
    material_id = await in_review(client, ai, SPLIT)
    before_any = await ask_start(client, material_id)
    await know(client, material_id, "O1")
    during = await ask_start(client, material_id)
    between = await take_quiz(client, material_id)
    too_early = await ask_start(client, material_id)

    for refused in (before_any, during, too_early):
        assert (refused.status_code, refused.json()["detail"]) == (409, assessment.NOT_YET)
    assert between["assessment"] is None
    assert writer_requests(ai) == []

    material_id = await quizzed_all(client, ai, "probe")
    shown = (await view(client, material_id))["assessment"]
    assert (shown["started"], shown["objective"]) == (False, "Objective O1")
    assert shown["open_ideas"] == ["Concept C1"]
    # A learner can start with an open gap.
    assert (await start(client, material_id))["state"] == "assessment"


async def test_each_concept_gets_one_new_question_and_a_procedure_gets_a_second_one(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai)
    clock.time += timedelta(minutes=1)

    first, _ = await take_part(client, ai, material_id)
    second, _ = await take_part(client, ai, material_id)

    # C4 has no quiz question, so this is its first one.
    assert first == [
        "New use question 1 on C1?",
        "New use question 1 on C2?",
        "New why question 1 on C2?",
    ]
    assert second == ["New use question 1 on C3?", "New use question 1 on C4?"]
    assert len(writer_requests(ai)) == 2


async def test_one_call_writes_the_questions_of_an_objective_from_its_pages_and_no_learner_text(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [said("Think of a cell as a kitchen.")]
    ai.scripts["tutor_rating"] = [said("", "strong", asks=False)]
    ai.scripts["tutor_move"] = [said("Here is the next one.")]
    ai.scripts["question_writer"] = [written(O1_ASKS)]
    material_id = await in_review(client, ai, SPLIT)
    await start_ended(client, material_id)
    for _ in range(2):
        await send(client, material_id, "The learner said this.")
    await client.post(f"/api/materials/{material_id}/quiz/start")
    await take_quiz(client, material_id, "The learner answered this.")
    await know(client, material_id, "O2")
    await take_quiz(client, material_id)

    await start(client, material_id)

    [request] = writer_requests(ai)
    assert (request.model, request.effort) == ("claude-sonnet-5-6", "medium")
    # O1 is on pages 2 and 3.
    assert ai.page_count(request) == 2
    text = writer_text(request)
    listed = concepts_asked(text)
    assert [c["questions_to_write"] for c in listed] == [["use"], ["use", "why"]]
    assert "Question 1 on C1?" in text
    assert "Question 2 on C2?" in text
    assert "Think of a cell as a kitchen." in text
    assert "The learner said this." not in text
    assert "The learner answered this." not in text


async def test_the_verdicts_come_after_each_objective_and_the_learner_can_go_on_later(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_all(client, ai)
    before = explained(await view(client, material_id))
    shown = await start(client, material_id)
    ai.scripts["judge"] = [judged("reteach")]
    await reply_to(client, material_id)
    during = await once_read(client, material_id)

    assert explained(during) == before
    assert during["assessment"]["results"] == []

    _, after = await answer_on(client, ai, material_id, during)

    assert shown["assessment"]["running"]
    result = after["assessment"]
    assert not result["running"]
    assert [(c["name"], c["state"]) for c in result["results"]] == [
        ("Concept C1", "not_yet"),
        ("Concept C2", "explained"),
    ]
    assert result["objective"] == "Objective O2"
    assert await view(client, material_id) == after


@pytest.mark.parametrize(
    ("verdicts", "more", "state"),
    [
        (["move_on"], 0, "explained"),
        (["probe", "move_on"], 1, "explained"),
        (["probe", "probe"], 1, "not_yet"),
        (["probe", "reteach"], 1, "not_yet"),
        (["reteach"], 0, "not_yet"),
    ],
)
async def test_a_probe_brings_one_more_new_question_and_a_reteach_makes_a_gap_at_once(
    client: httpx.AsyncClient, ai: ScriptedAi, verdicts: list[str], more: int, state: str
) -> None:
    material_id = await quizzed_all(client, ai)
    await take_part(client, ai, material_id)

    # C3 gets the first verdict, C4 a move on, and then C3 the rest.
    asked, shown = await take_part(client, ai, material_id, verdicts[0], "move_on", *verdicts[1:])

    assert asked == [
        "New use question 1 on C3?",
        "New use question 1 on C4?",
        *["New use question 2 on C3?"] * more,
    ]
    assert concept_of(shown, "C3")["state"] == state
    # Each one more question comes from a call after its answer.
    assert len(writer_requests(ai)) == 2 + more


@pytest.mark.parametrize(
    ("verdicts", "state", "move_ons"),
    [
        (["move_on", "move_on", "move_on"], "explained", 2),
        (["move_on", "move_on", "reteach"], "not_yet", 1),
        (["move_on", "reteach", "move_on"], "not_yet", 1),
    ],
)
async def test_a_procedure_needs_a_move_on_for_both_of_its_questions(
    client: httpx.AsyncClient, ai: ScriptedAi, verdicts: list[str], state: str, move_ons: int
) -> None:
    material_id = await quizzed_all(client, ai)

    asked, shown = await take_part(client, ai, material_id, *verdicts)

    assert len(asked) == 3
    c2 = concept_of(shown, "C2")
    assert (c2["state"], c2["move_ons"], c2["question_count"]) == (state, move_ons, 2)


async def test_the_final_assessment_has_the_last_word_on_a_concept(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    # The quiz leaves a gap on C1, and both questions on C2 get a move on.
    material_id = await quizzed_all(client, ai, "reteach")

    _, shown = await take_part(client, ai, material_id, "move_on", "reteach", "move_on")

    assert concept_of(shown, "C1")["state"] == "explained"
    assert concept_of(shown, "C1")["reason"] is None
    c2 = concept_of(shown, "C2")
    assert (c2["state"], c2["reason"]) == ("not_yet", "Hint: reteach.")
    # The questions of the final assessment are none of the three tries.
    assert [r.tries for r in await rows(empty_database, MasteryRecord)] == [1, 1, 1]


@pytest.mark.parametrize(
    ("last", "complete", "explained_count", "open_ideas"),
    [("move_on", True, 4, []), ("reteach", False, 3, ["Concept C4"])],
)
async def test_a_session_is_complete_only_when_every_concept_has_a_move_on(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    last: str,
    complete: bool,
    explained_count: int,
    open_ideas: list[str],
) -> None:
    material_id = await quizzed_all(client, ai)
    # Every quiz answer got a move on, and that is not enough.
    before = (await view(client, material_id))["assessment"]
    _, half = await take_part(client, ai, material_id)
    assert (before["complete"], half["assessment"]["complete"]) == (False, False)
    assert await sessions(client) == [False]

    _, shown = await take_part(client, ai, material_id, "move_on", last)

    result = shown["assessment"]
    assert (result["complete"], result["objective"]) == (complete, None)
    assert (result["explained"], result["concept_count"]) == (explained_count, 4)
    assert result["open_ideas"] == open_ideas
    assert await sessions(client) == [complete]
    again = await ask_start(client, material_id)
    assert (again.status_code, again.json()["detail"]) == (409, assessment.NOTHING_LEFT)


async def test_a_removed_objective_gets_no_question_and_does_not_count(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["question_writer"] = [written(O2_ASKS)]
    material_id = await in_review(client, ai, SPLIT)
    await remove(client, material_id, "O1")
    ai.scripts["judge"] = [judged()]
    await know(client, material_id, "O2")
    await take_quiz(client, material_id)

    asked, shown = await take_part(client, ai, material_id)

    assert asked == ["New use question 1 on C3?", "New use question 1 on C4?"]
    result = shown["assessment"]
    assert (result["explained"], result["concept_count"], result["complete"]) == (2, 2, True)


async def test_no_work_on_a_gap_starts_while_a_question_of_the_assessment_is_open(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_all(client, ai, "reteach")
    shown = await start(client, material_id)

    refused = await work(client, material_id, "Concept C1")

    assert refused.status_code == 409
    assert not any(c["can_work"] for o in shown["objectives"] for c in o["concepts"])
    assert (await view(client, material_id))["assessment"] == shown["assessment"]


async def test_a_move_on_closes_the_question_of_a_new_try_that_still_waited(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_all(client, ai, "reteach")
    await work(client, material_id, "Concept C1")
    ai.scripts["tutor"] = [tried()]
    await explain(client, material_id, None)
    waits = concept_of((await later(client, material_id)).json(), "C1")

    _, shown = await take_part(client, ai, material_id)

    assert waits["can_work"] is True
    c1 = concept_of(shown, "C1")
    assert (c1["state"], c1["can_work"], c1["can_try_again"]) == ("explained", False, False)


async def test_the_tutor_reads_the_reason_of_a_gap_that_only_the_final_assessment_found(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    # The quiz leaves a gap on C3, and only the final assessment finds the one on C1.
    material_id = await quizzed_all(client, ai, "move_on", "move_on", "move_on", "reteach")
    clock.time += timedelta(minutes=1)
    await take_part(client, ai, material_id, "reteach")
    clock.time += timedelta(hours=2)
    await work(client, material_id, "Concept C3")
    ai.scripts["tutor"] = [tried()]

    await explain(client, material_id, None)

    words = handoff(tutor_requests(ai)[-1])
    assert 'The judge\'s reason: "The full reason of a reteach."' in words
    assert "Suro could not check an answer on it." not in words
    # An answer in the final assessment is no message to the tutor.
    assert '{"quiz_answer": "My answer."}' in words
    assert '{"learner_message": "My answer."}' not in words


async def test_after_the_final_assessment_of_the_only_objective_a_message_makes_no_paid_call(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    # With a second objective, its quiz would hide a fault in how the state is found.
    split = split_json([objective("O1", [concept("C1"), concept("C2")])])
    material_id = await quizzed_all(client, ai, split=split)
    _, shown = await take_part(client, ai, material_id)
    calls = len(ai.requests)

    message = await client.post(MESSAGES.format(material_id), json={"text": "Hello."})

    assert shown["state"] == "results"
    assert (message.status_code, len(ai.requests)) == (409, calls)
