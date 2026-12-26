import asyncio

import httpx
import pytest

from suro.database import Database
from suro.outside import BROKEN_OFF, OutsideServices
from suro.outside.storage import LocalStorage
from tests.quiz_support import view
from tests.review_support import (
    CHANGE,
    KNOW,
    ORDER,
    QUESTION_TYPES,
    REMOVED,
    id_of,
    in_review,
    material,
    order,
    remove,
    titles,
)
from tests.support import (
    FixedClock,
    HeldAi,
    ScriptedAi,
    ai_reply,
    concept,
    objective,
    open_client,
    split_json,
)
from tests.teaching_support import START, said, start_ended, tutor_requests


def notices(shown: dict) -> dict[str, tuple[list[str], list[str]]]:
    """For each kept objective with a notice: what it builds on that is later, and removed."""
    return {
        o["title"]: (o["builds_on_later"], o["builds_on_removed"])
        for o in shown["objectives"]
        if o["builds_on_later"] or o["builds_on_removed"]
    }


async def test_a_start_with_no_change_teaches_the_first_objective_of_suros_order(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai)
    ai.scripts["tutor"] = [said()]
    shown = await material(client, material_id)

    await start_ended(client, material_id)

    assert titles(shown) == ["O1", "O2", "O3"]
    assert notices(shown) == {}
    [request] = tutor_requests(ai)
    assert 'the objective "Objective O1"' in request.messages[0]["content"][-1]["text"]


async def test_the_learners_order_stays_and_the_teaching_starts_with_its_first_objective(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai)
    ai.scripts["tutor"] = [said()]

    changed = await order(client, material_id, "O3", "O1", "O2")
    await start_ended(client, material_id)

    assert changed.status_code == 200
    assert titles(changed.json()) == ["O3", "O1", "O2"]
    assert titles(await material(client, material_id)) == ["O3", "O1", "O2"]
    [request] = tutor_requests(ai)
    instructions = request.messages[0]["content"][-1]["text"]
    assert 'the objective "Objective O3"' in instructions
    # It builds on a concept of O2, which now comes later.
    assert "earlier concepts" not in instructions
    assert "The learner may not know those concepts" in instructions
    panel = (await view(client, material_id))["objectives"]
    assert [o["title"] for o in panel] == ["Objective O3", "Objective O1", "Objective O2"]


async def test_an_objective_before_one_that_it_builds_on_is_allowed_and_named(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai)

    changed = await order(client, material_id, "O3", "O2", "O1")

    assert changed.status_code == 200
    assert notices(changed.json()) == {
        "Objective O3": (["Objective O2"], []),
        "Objective O2": (["Objective O1"], []),
    }
    back = await order(client, material_id, "O1", "O2", "O3")
    assert notices(back.json()) == {}


async def test_an_order_that_does_not_hold_each_objective_once_is_refused(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai)
    ids = [o["id"] for o in (await material(client, material_id))["objectives"]]

    refused = [
        await client.post(ORDER.format(material_id), json={"objective_ids": wrong})
        for wrong in (ids[:2], [*ids, ids[0]], [ids[0], ids[1], 10**6], [])
    ]

    assert [r.status_code for r in refused] == [409] * 4
    assert "Reload the page" in refused[0].json()["detail"]
    assert titles(await material(client, material_id)) == ["O1", "O2", "O3"]


async def test_a_removed_objective_is_not_taught_and_its_concepts_are_skipped(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai)
    ai.scripts["tutor"] = [said()]

    changed = await remove(client, material_id, "O1")
    await start_ended(client, material_id)

    assert (titles(changed.json()), titles(changed.json(), removed=True)) == (["O2", "O3"], ["O1"])
    # O2 builds on an objective that Suro does not teach now.
    assert notices(changed.json()) == {"Objective O2": ([], ["Objective O1"])}
    [request] = tutor_requests(ai)
    assert 'the objective "Objective O2"' in request.messages[0]["content"][-1]["text"]
    panel = (await view(client, material_id))["objectives"]
    assert [(o["removed"], {c["state"] for c in o["concepts"]}) for o in panel] == [
        (True, {"skipped"}),
        (False, {"not_asked"}),
        (False, {"not_asked"}),
    ]


async def test_a_removed_objective_can_come_back_to_its_place(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai)
    await remove(client, material_id, "O1")

    back = await remove(client, material_id, "O1", removed=False)

    assert (titles(back.json()), titles(back.json(), removed=True)) == (["O1", "O2", "O3"], [])
    panel = (await view(client, material_id))["objectives"]
    assert {c["state"] for o in panel for c in o["concepts"]} == {"not_asked"}


async def test_the_last_objective_with_concepts_cannot_be_removed(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    split = split_json(
        [
            objective("O1", []),
            objective("O2", [concept("C1"), concept("C2")]),
            objective("O3", [concept("C3"), concept("C4")]),
        ]
    )
    material_id = await in_review(client, ai, split)
    await remove(client, material_id, "O3")

    refused = await remove(client, material_id, "O2")
    empty = await remove(client, material_id, "O1")

    assert refused.status_code == 409
    assert "last objective" in refused.json()["detail"]
    # An objective with no concepts teaches nothing, so it can go.
    assert empty.status_code == 200
    assert titles(await material(client, material_id)) == ["O2"]


async def test_no_change_of_the_review_is_possible_after_the_teaching_started(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai)
    ai.scripts["tutor"] = [said()]
    await start_ended(client, material_id)

    refused = [
        await order(client, material_id, "O3", "O2", "O1"),
        await remove(client, material_id, "O2"),
        await client.post(QUESTION_TYPES.format(material_id), json={"types": ["explain"]}),
    ]

    assert [r.status_code for r in refused] == [409] * 3
    assert "has started" in refused[0].json()["detail"]
    shown = await material(client, material_id)
    assert (titles(shown), shown["question_types"]) == (["O1", "O2", "O3"], [])


async def test_an_order_after_a_failed_start_teaches_the_new_first_objective(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai)
    ai.scripts["tutor"] = [ai_reply("", stop_reason=BROKEN_OFF), said()]
    failed = await start_ended(client, material_id)

    changed = await order(client, material_id, "O3", "O1", "O2")
    started = await start_ended(client, material_id)

    assert (failed[-1]["type"], changed.status_code) == ("failed", 200)
    assert started[-1]["type"] == "replied"
    first, second = tutor_requests(ai)
    # O3 is on pages 3 to 5: its own, and the page of the concept that it builds on.
    assert ai.page_count(second) == 3
    assert ai.document(first) != ai.document(second)
    # The conversation is on O3 too, so its quiz asks about O3.
    moved = await client.post(f"/api/materials/{material_id}/teaching/messages", json={"text": "A"})
    assert moved.status_code == 200
    assert "Concept C5" in tutor_requests(ai)[-1].messages[-1]["content"][-1]["text"]


async def test_no_change_of_the_review_is_possible_while_the_teaching_starts(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi("tutor")
    held.scripts["tutor"] = [said()]
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await in_review(client, held)
        starting = asyncio.create_task(client.post(START.format(material_id)))
        async with asyncio.timeout(5):
            await held.asked.wait()
        shown = await material(client, material_id)
        first = {"objective_id": id_of(shown, "O1")}
        refused = [
            await order(client, material_id, "O3", "O2", "O1"),
            await remove(client, material_id, "O1"),
            await client.post(QUESTION_TYPES.format(material_id), json={"types": ["explain"]}),
            await client.post(CHANGE.format(material_id), json={"text": "Change."}),
            await client.post(KNOW.format(material_id), json=first),
        ]
        held.release.set()
        await starting

    assert [r.status_code for r in refused] == [409] * 5
    assert {"still working" in r.json()["detail"] for r in refused} == {True}


async def test_the_learner_changes_only_an_objective_of_the_material(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    first = await in_review(client, ai)
    second = await in_review(client, ai)
    other = id_of(await material(client, first), "O1")

    wrong = await client.post(REMOVED.format(second), json={"objective_id": other, "removed": True})
    missing = await client.post(ORDER.format(10**6), json={"objective_ids": []})

    assert (wrong.status_code, missing.status_code) == (409, 404)
    assert titles(await material(client, first)) == ["O1", "O2", "O3"]


async def test_the_preferred_question_types_reach_the_tutor_for_practice_questions_only(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    plain, preferring = await in_review(client, ai), await in_review(client, ai)
    ai.scripts["tutor"] = [said()]

    saved = await client.post(
        QUESTION_TYPES.format(preferring),
        json={"types": ["identification", "multiple_choice", "identification"]},
    )
    await start_ended(client, plain)
    await start_ended(client, preferring)

    assert saved.json()["question_types"] == ["multiple_choice", "identification"]
    without, with_types = [r.messages[0]["content"][-1]["text"] for r in tutor_requests(ai)]
    assert "multiple choice" not in without
    [line] = set(with_types.splitlines()) - set(without.splitlines())
    assert "multiple choice" in line
    assert "practice questions only" in line


@pytest.mark.parametrize("types", [["essay"], "explain"])
async def test_an_unknown_question_type_is_refused(
    client: httpx.AsyncClient, ai: ScriptedAi, types: object
) -> None:
    material_id = await in_review(client, ai)

    refused = await client.post(QUESTION_TYPES.format(material_id), json={"types": types})

    assert refused.status_code == 422
    assert (await material(client, material_id))["question_types"] == []


async def test_the_review_shows_no_mastery_criterion_and_takes_none(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai)

    shown = await material(client, material_id)
    schema = (await client.get("/openapi.json")).json()

    assert "riterion" not in str(shown)
    # No request and no reply of the whole API has a field for it.
    assert "riterion" not in str(
        [list(s.get("properties", {})) for s in schema["components"]["schemas"].values()]
    )
