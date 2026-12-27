"""What the tests of the work on more than one objective share."""

from typing import Any

import httpx

from tests.quiz_support import answer, judged, settled, view
from tests.review_support import KNOW, id_of, in_review, material
from tests.support import ScriptedAi, checks_ended
from tests.teaching_support import said


async def know(client: httpx.AsyncClient, material_id: int, title: str) -> httpx.Response:
    """The learner knows the objective: its quiz opens. It waits for the check of its pages."""
    objective_id = id_of(await material(client, material_id), title)
    known = await client.post(KNOW.format(material_id), json={"objective_id": objective_id})
    await checks_ended()
    return known


async def take_quiz(
    client: httpx.AsyncClient, material_id: int, text: str = "My answer."
) -> dict[str, Any]:
    """Answers each question that is still open in the quiz, and returns the view after it."""
    shown = await view(client, material_id)
    while shown["quiz"]["question"] is not None:
        assert (await answer(client, material_id, text, shown)).status_code == 200
        shown = await settled(client, material_id)
    return shown


async def quizzed_known(
    client: httpx.AsyncClient, ai: ScriptedAi, *verdicts: str, title: str = "O1"
) -> int:
    """A material of REVIEW_SPLIT whose first quiz is over, with no teaching before it.

    The verdicts are those of the first questions, and each later one is a move on.
    """
    material_id = await in_review(client, ai)
    ai.scripts["judge"] = [*(judged(v, f"The reason of a {v}.") for v in verdicts), judged()]
    ai.scripts.setdefault("tutor", [said()])
    assert (await know(client, material_id, title)).status_code == 200
    await take_quiz(client, material_id)
    return material_id
