"""What the tests of the review of the objectives share."""

import json
from typing import Any

import httpx

from tests.support import ScriptedAi, ai_reply, concept, give_pdf, objective, split_json

ORDER = "/api/materials/{}/objectives/order"
REMOVED = "/api/materials/{}/objectives/removed"
QUESTION_TYPES = "/api/materials/{}/objectives/question-types"
CHANGE = "/api/materials/{}/objectives/change"
KNOW = "/api/materials/{}/objectives/know"

# O2 builds on a concept of O1, and O3 on a concept of O2.
REVIEW_SPLIT = split_json(
    [
        objective("O1", [concept("C1", "fact_or_definition"), concept("C2", pages=[2])]),
        objective("O2", [concept("C3", pages=[3]), concept("C4", pages=[3])], builds_on=("C1",)),
        objective("O3", [concept("C5", pages=[4]), concept("C6", pages=[5])], builds_on=("C3",)),
    ]
)


async def in_review(client: httpx.AsyncClient, ai: ScriptedAi, split: str = REVIEW_SPLIT) -> int:
    """A material that Suro has read, whose teaching has not started."""
    ai.replies = [ai_reply(split)]
    return await give_pdf(client, 5)


async def material(client: httpx.AsyncClient, material_id: int) -> dict[str, Any]:
    return (await client.get(f"/api/materials/{material_id}")).json()


def titles(shown: dict[str, Any], *, removed: bool = False) -> list[str]:
    """The titles of the objectives in order: those that the learner keeps, or the removed ones."""
    return [
        o["title"].removeprefix("Objective ")
        for o in shown["objectives"]
        if o["removed"] == removed
    ]


def id_of(shown: dict[str, Any], title: str) -> int:
    return next(o["id"] for o in shown["objectives"] if o["title"] == f"Objective {title}")


async def order(client: httpx.AsyncClient, material_id: int, *wanted: str) -> httpx.Response:
    """Puts the objectives with these titles in this order."""
    shown = await material(client, material_id)
    ids = [id_of(shown, title) for title in wanted]
    return await client.post(ORDER.format(material_id), json={"objective_ids": ids})


async def remove(
    client: httpx.AsyncClient, material_id: int, title: str, *, removed: bool = True
) -> httpx.Response:
    """Removes the objective with this title, or puts it back."""
    objective_id = id_of(await material(client, material_id), title)
    body = {"objective_id": objective_id, "removed": removed}
    return await client.post(REMOVED.format(material_id), json=body)


def kept(objective_id: str, *concepts: str, builds_on: tuple[str, ...] = ()) -> dict[str, Any]:
    """An objective in the reply to a change, with the title that the split gave it."""
    return {
        "id": objective_id,
        "title": f"Objective {objective_id}",
        "from_material": False,
        "builds_on": list(builds_on),
        "concepts": list(concepts),
    }


# The objectives of REVIEW_SPLIT as they are.
O1 = kept("O1", "C1", "C2")
O2 = kept("O2", "C3", "C4", builds_on=("C1",))
O3 = kept("O3", "C5", "C6", builds_on=("C3",))


def change_json(
    *objectives: dict[str, Any], new: tuple[dict[str, Any], ...] = (), **fields: Any
) -> str:
    """The reply to a request to change the objectives."""
    reply = {"decision": "change", "reason": "", "objectives": objectives, "new_concepts": new}
    return json.dumps(reply | fields)


def declined(reason: str) -> str:
    return change_json(decision="decline", reason=reason)


async def ask_change(
    client: httpx.AsyncClient, ai: ScriptedAi, material_id: int, reply: Any, text: str = "Change."
) -> dict[str, Any]:
    """Asks for a change that gets this reply, and returns the material after it."""
    ai.scripts["objective_change"] = [ai_reply(reply) if isinstance(reply, str) else reply]
    asked = await client.post(CHANGE.format(material_id), json={"text": text})
    assert (asked.status_code, asked.json()["change"]) == (
        202,
        {"state": "running", "reason": None},
    )
    return await material(client, material_id)
