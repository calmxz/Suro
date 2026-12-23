"""What the tests of the refusals share."""

from typing import Any

import httpx

from tests.quiz_support import QUIZ_START, answer, settled, view
from tests.teaching_support import events

AGAIN = "/api/materials/{}/gap/again"


def concept_of(shown: dict[str, Any], name: str) -> dict[str, Any]:
    """The concept as the panel shows it, such as C1."""
    return next(
        c for o in shown["objectives"] for c in o["concepts"] if c["name"] == f"Concept {name}"
    )


def states(shown: dict[str, Any]) -> list[str]:
    """The state of each concept of the first objective."""
    return [c["state"] for c in shown["objectives"][0]["concepts"]]


async def ask_again(client: httpx.AsyncClient, material_id: int, name: str) -> httpx.Response:
    concept_id = concept_of(await view(client, material_id), name)["id"]
    return await client.post(AGAIN.format(material_id), json={"concept_id": concept_id})


async def again(client: httpx.AsyncClient, material_id: int, name: str) -> list[dict[str, Any]]:
    """The learner asks Suro to try the concept again, or for a new question on it."""
    response = await ask_again(client, material_id, name)
    assert response.status_code == 200, response.text
    return events(response)


def can_try_again(shown: dict[str, Any]) -> list[str]:
    return [
        c["name"].removeprefix("Concept ")
        for o in shown["objectives"]
        for c in o["concepts"]
        if c["can_try_again"]
    ]


async def quiz_questions(client: httpx.AsyncClient, material_id: int) -> list[str]:
    """Starts the quiz, answers each of its questions, and returns them."""
    shown = (await client.post(QUIZ_START.format(material_id))).json()
    asked = []
    while shown["quiz"] and shown["quiz"]["question"] is not None:
        asked.append(shown["turns"][-1]["text"])
        assert (await answer(client, material_id, "My answer.")).status_code == 200
        shown = await settled(client, material_id)
    return asked
