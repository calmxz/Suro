"""What the tests of the work on a concept after the quiz share."""

from typing import Any

import httpx
from sqlalchemy import select, update

from suro.database import Database
from suro.gap.gap_models import TryQuestion
from suro.models import TutorConversation
from suro.outside import AiReply
from tests.quiz_support import answer, in_quiz, judged, settled, view
from tests.support import ScriptedAi
from tests.teaching_support import events, said

BREAK = "/api/materials/{}/quiz/break"
WORK = "/api/materials/{}/gap/work"
EXPLAIN = "/api/materials/{}/gap/explain"
GAP_ANSWERS = "/api/materials/{}/gap/answers"
ASK = "/api/materials/{}/gap/ask"
LATER = "/api/materials/{}/gap/later"

# A side question, and the reply to it.
SIDE = "What does fuel mean here?"
SIDE_REPLY = "Fuel is what a cell uses up."

C1_REASON = (
    "Your answer said that cells make energy. It did not say that the energy comes from food."
)
C1_HINT = "Your answer leaves out where the energy comes from."
C2_REASON = "Your answer said that cells eat light. That is not correct, because they use food."
C2_HINT = "Your answer gets the source of the energy wrong."
C2_SECOND_REASON = "Your answer said that cells store energy. It did not say how they use it."
# The verdicts in the order of the questions: C1, C2 twice, C3 twice, C4 twice. C1 and C2 are
# not explained yet.
WITH_GAPS = [
    judged("probe", C1_REASON, hint=C1_HINT),
    judged("reteach", C2_REASON, hint=C2_HINT),
    judged("probe", C2_SECOND_REASON, hint="Your answer stops short."),
    judged(),
    judged(),
    judged(),
    judged(),
]
ALL_MOVE_ON = [judged()] * 7

TRY_QUESTION = "A cell has no food for a day. What happens to the energy that it makes?"
TRY_ANSWER = "It makes less."
TRY_CRITERION = "The answer says that a cell makes its energy from food, so less food means less."


def tried(message: str = "Think of food as fuel.", question: str = TRY_QUESTION) -> AiReply:
    """The tutor's reply with the question of a new try."""
    return said(message, asks=False, new_try=(question, TRY_ANSWER, TRY_CRITERION))


async def quizzed(
    client: httpx.AsyncClient, ai: ScriptedAi, verdicts: list[AiReply] | None = None
) -> int:
    """A material whose quiz is over, with these verdicts."""
    ai.scripts["judge"] = list(WITH_GAPS if verdicts is None else verdicts)
    material_id = await in_quiz(client, ai)
    shown = None
    for n in range(len(ai.scripts["judge"])):
        await answer(client, material_id, f"My answer {n}.", shown)
        shown = await settled(client, material_id)
    return material_id


async def concept_ids(client: httpx.AsyncClient, material_id: int) -> dict[str, int]:
    shown = await view(client, material_id)
    return {c["name"]: c["id"] for o in shown["objectives"] for c in o["concepts"]}


async def take_break(client: httpx.AsyncClient, material_id: int) -> httpx.Response:
    return await client.post(BREAK.format(material_id))


async def work(client: httpx.AsyncClient, material_id: int, name: str) -> httpx.Response:
    concept_id = (await concept_ids(client, material_id))[name]
    return await client.post(WORK.format(material_id), json={"concept_id": concept_id})


async def later(client: httpx.AsyncClient, material_id: int) -> httpx.Response:
    return await client.post(LATER.format(material_id))


async def in_work(client: httpx.AsyncClient, ai: ScriptedAi, name: str = "Concept C1") -> int:
    """A material whose learner works on the concept, before its explanation."""
    material_id = await quizzed(client, ai)
    await work(client, material_id, name)
    return material_id


async def ask_explanation(
    client: httpx.AsyncClient, material_id: int, text: str | None
) -> httpx.Response:
    """Asks for the explanation of the concept in work, or of no concept when there is none."""
    gap = (await view(client, material_id))["gap"] or {"concept_id": 0}
    body = {"concept_id": gap["concept_id"], "text": text}
    return await client.post(EXPLAIN.format(material_id), json=body)


async def explain(client: httpx.AsyncClient, material_id: int, text: str | None) -> list[Any]:
    return events(await ask_explanation(client, material_id, text))


async def answer_try(
    client: httpx.AsyncClient, material_id: int, text: str, shown: dict[str, Any] | None = None
) -> httpx.Response:
    """Answers the open question of the try, or no question when there is none."""
    question_id = ((shown or await view(client, material_id))["gap"] or {}).get("question_id") or 0
    body = {"question_id": question_id, "text": text}
    return await client.post(GAP_ANSWERS.format(material_id), json=body)


async def ask_side(
    client: httpx.AsyncClient, material_id: int, text: str, shown: dict[str, Any] | None = None
) -> httpx.Response:
    """Asks Suro something at the open question of the try."""
    gap = (shown or await view(client, material_id))["gap"]
    body = {"question_id": gap["question_id"], "text": text}
    return await client.post(ASK.format(material_id), json=body)


async def ask_first(client: httpx.AsyncClient, material_id: int, text: str) -> list[Any]:
    return events(await ask_side(client, material_id, text))


def side_reply(message: str = SIDE_REPLY) -> AiReply:
    return said(message, asks=False)


async def at_try_question(client: httpx.AsyncClient, ai: ScriptedAi, name: str = "Concept C1"):
    """A material whose learner has the open question of a new try on the concept."""
    material_id = await in_work(client, ai, name)
    ai.scripts["tutor"] = [tried()]
    replied = await explain(client, material_id, None)
    assert replied[-1]["type"] == "replied"
    return material_id


async def conversation(database: Database) -> TutorConversation:
    async with database.transaction() as db:
        return (await db.scalars(select(TutorConversation))).one()


async def try_questions(database: Database) -> list[TryQuestion]:
    async with database.transaction() as db:
        return list((await db.scalars(select(TryQuestion).order_by(TryQuestion.id))).all())


async def count_for_the_first_only(database: Database) -> None:
    """Each saved question of a new try counts for one question, as before ADR 0034."""
    async with database.transaction() as db:
        await db.execute(update(TryQuestion).values(also_counts_for=[]))
