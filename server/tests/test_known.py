"""'I know this': the learner skips the teaching of an objective and takes its quiz."""

import asyncio

import httpx
import pytest

from suro.database import Database
from suro.models import DoubtCheck, MasteryRecord, TutorConversation
from suro.outside import OutsideServices
from suro.outside.storage import LocalStorage
from tests.gap_support import EXPLAIN, WORK
from tests.quiz_support import answer, judged, settled, view
from tests.review_support import KNOW, id_of, in_review, material, order, remove
from tests.support import (
    FixedClock,
    HeldAi,
    ScriptedAi,
    ai_reply,
    checks_ended,
    concept,
    objective,
    open_client,
    refuse,
    spend,
    split_json,
)
from tests.teaching_support import START, events, note_of, rows, said, start_ended, tutor_requests


async def know(client: httpx.AsyncClient, material_id: int, title: str) -> httpx.Response:
    objective_id = id_of(await material(client, material_id), title)
    known = await client.post(KNOW.format(material_id), json={"objective_id": objective_id})
    await checks_ended()
    return known


@pytest.mark.parametrize(
    ("title", "first_question"), [("O1", "Question 1 on C1?"), ("O3", "Question 1 on C5?")]
)
async def test_i_know_this_opens_the_quiz_of_that_objective_and_changes_no_record(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    title: str,
    first_question: str,
) -> None:
    material_id = await in_review(client, ai)

    known = await know(client, material_id, title)

    shown = known.json()
    assert (known.status_code, shown["state"]) == (200, "quiz")
    assert shown["turns"] == [{"role": "tutor", "text": first_question}]
    assert tutor_requests(ai) == []
    assert await rows(empty_database, MasteryRecord) == []
    assert {c["state"] for o in shown["objectives"] for c in o["concepts"]} == {"not_asked"}
    # The check for doubted statements runs as it does before a teaching.
    [check] = await rows(empty_database, DoubtCheck)
    assert check.objective_id == id_of(await material(client, material_id), title)


async def test_only_the_verdicts_of_the_quiz_make_a_known_concept_explained(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai)
    ai.scripts["judge"] = [judged("move_on"), judged("probe", "It is vague."), judged("move_on")]
    await know(client, material_id, "O1")

    for text in ("First.", "Second.", "Third."):
        assert (await answer(client, material_id, text)).status_code == 200
        await settled(client, material_id)

    shown = await view(client, material_id)
    assert shown["state"] == "results"
    assert [c["state"] for c in shown["quiz"]["results"]] == ["explained", "not_yet"]


async def test_a_gap_after_a_skipped_teaching_gets_the_tutor_with_the_pages_of_the_objective(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai)
    ai.scripts["judge"] = [judged("reteach", "It is wrong.")]
    ai.scripts["tutor"] = [said("Again.", asks=False, new_try=("A new one?", "Yes.", "It says."))]
    await know(client, material_id, "O1")
    for text in ("First.", "Second.", "Third."):
        await answer(client, material_id, text)
        await settled(client, material_id)
    concept_id = (await view(client, material_id))["quiz"]["results"][0]["id"]

    await client.post(WORK.format(material_id), json={"concept_id": concept_id})
    explained = events(await client.post(EXPLAIN.format(material_id), json={"text": None}))

    assert explained[-1]["state"] == "gap_question"
    [request] = tutor_requests(ai)
    # O1 is on pages 1 and 2.
    assert ai.page_count(request) == 2
    instructions = request.messages[0]["content"][-1]["text"]
    assert "skipped the teaching" in instructions
    assert "Start now" not in instructions
    assert "Concept C1" in note_of(request)


async def test_an_objective_that_is_removed_or_has_no_quiz_question_opens_no_quiz(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    bare = [concept("C1") | {"questions": []}, concept("C2") | {"questions": []}]
    split = split_json(
        [
            objective("O1", bare),
            objective("O2", [concept("C3"), concept("C4")]),
            objective("O3", [concept("C5"), concept("C6")]),
        ]
    )
    material_id = await in_review(client, ai, split)
    await remove(client, material_id, "O3")
    uploads = len(ai.uploads)

    refused = [await know(client, material_id, title) for title in ("O1", "O3")]
    missing = await client.post(KNOW.format(material_id), json={"objective_id": 10**6})

    assert [r.status_code for r in (*refused, missing)] == [409] * 3
    assert "no quiz question" in refused[0].json()["detail"]
    assert "removed" in refused[1].json()["detail"]
    assert len(ai.uploads) == uploads
    assert [o["can_quiz"] for o in (await material(client, material_id))["objectives"]] == [
        False,
        True,
        False,
    ]


async def test_after_i_know_this_the_teaching_cannot_start_and_the_review_is_closed(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai)
    await know(client, material_id, "O2")

    refused = [
        await client.post(START.format(material_id)),
        await know(client, material_id, "O1"),
        await order(client, material_id, "O3", "O2", "O1"),
    ]

    assert [r.status_code for r in refused] == [409] * 3


async def test_two_clicks_at_once_open_one_quiz(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi("doubt_check")
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await in_review(client, held)
        objective_id = id_of(await material(client, material_id), "O1")
        uploads = len(held.uploads)

        async def click() -> httpx.Response:
            return await client.post(KNOW.format(material_id), json={"objective_id": objective_id})

        # The quiz does not wait for the check.
        replies = await asyncio.gather(click(), click())
        held.release.set()

    assert sorted(r.status_code for r in replies) == [200, 409]
    assert len(held.uploads) == uploads + 1
    assert held.jobs().count("doubt_check") == 1
    assert len(await rows(empty_database, TutorConversation)) == 1


async def test_a_quiz_that_cannot_open_says_so_and_can_open_later(
    client: httpx.AsyncClient, ai: ScriptedAi, monkeypatch: pytest.MonkeyPatch
) -> None:
    material_id = await in_review(client, ai)

    with monkeypatch.context() as broken:
        broken.setattr(ai, "upload", refuse)
        failed = await know(client, material_id, "O1")
    again = await know(client, material_id, "O1")

    assert failed.status_code == 503
    assert failed.json()["detail"] == "Suro could not open this quiz. Try again."
    assert (again.status_code, again.json()["state"], again.json()["failure"]) == (
        200,
        "quiz",
        None,
    )


async def test_i_know_this_after_a_failed_start_uses_its_upload(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai)
    ai.scripts["tutor"] = [ai_reply(stop_reason="refusal")]
    await start_ended(client, material_id)
    uploads = len(ai.uploads)

    known = await know(client, material_id, "O1")

    assert known.json()["state"] == "quiz"
    assert len(ai.uploads) == uploads
    assert ai.jobs().count("doubt_check") == 1


async def test_with_no_budget_i_know_this_opens_no_quiz(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await in_review(client, ai)
    await spend(empty_database, "20", clock.now())

    refused = await know(client, material_id, "O1")

    assert refused.status_code == 429
    assert "11 January 2026" in refused.json()["detail"]
    assert "doubt_check" not in ai.jobs()
