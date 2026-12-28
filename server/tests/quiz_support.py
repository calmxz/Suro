"""What the tests of the quiz share."""

import asyncio
import json
from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from suro.database import Database
from suro.models import MasteryRecord, QuizAnswer
from suro.outside import AiReply, AiRequest
from suro.quiz import quiz_judging
from tests.support import ScriptedAi, ai_reply, concept, give_pdf, objective, refuse, split_json
from tests.teaching_support import OFFER, TEACHING, rated, said, send

QUIZ_START = "/api/materials/{}/quiz/start"
QUIZ_ANSWERS = "/api/materials/{}/quiz/answers"
READ_AGAIN = "/api/materials/{}/quiz/read-again"

# The first objective: a fact with 1 quiz question, then three concepts with 2 each.
QUIZ_SPLIT = split_json(
    [
        objective(
            "O1",
            [
                concept("C1", "fact_or_definition", pages=[2]),
                concept("C2", pages=[3, 2]),
                concept("C3", pages=[3]),
                concept("C4", "procedure_or_calculation", pages=[2]),
            ],
        ),
        objective("O2", [concept("C5", pages=[4]), concept("C6", pages=[4])]),
    ]
)
PAGES: list[str | bytes] = [f"Page {n} says that cells make energy from food." for n in range(1, 5)]
# The questions of the quiz in order: one concept at a time.
QUESTIONS = [
    "Question 1 on C1?",
    "Question 1 on C2?",
    "Question 2 on C2?",
    "Question 1 on C3?",
    "Question 2 on C3?",
    "Question 1 on C4?",
    "Question 2 on C4?",
]


REFUSED = ai_reply("", stop_reason="refusal", refusal_category="bio")


def judged(
    verdict: str = "move_on",
    reason: str = "Nothing",
    *,
    hint: str | None = None,
    stop_reason: str = "end_turn",
) -> AiReply:
    """A judge's reply. With no hint, it is a reply from before the hint."""
    reply = {"reason": reason, "verdict": verdict}
    if hint is not None:
        reply["hint"] = hint
    return ai_reply(json.dumps(reply), stop_reason=stop_reason)


def judge_requests(ai: ScriptedAi) -> list[AiRequest]:
    return [request for request in ai.requests if request.job == "judge"]


def judge_message(request: AiRequest) -> str:
    """The passage and the rest of the message, as the judge reads them one after the other."""
    [message] = request.messages
    passage, rest = message["content"][-2:]
    return passage["text"] + rest["text"]


async def ready(client: httpx.AsyncClient, ai: ScriptedAi) -> int:
    ai.replies = [ai_reply(QUIZ_SPLIT)]
    ai.scripts.setdefault("judge", [judged()])
    material_id = await give_pdf(client, PAGES)
    ai.scripts.setdefault("tutor", [said()])
    ai.scripts.setdefault("tutor_rating", rated("strong"))
    ai.scripts.setdefault("tutor_move", [said()])
    response = await client.post(f"/api/materials/{material_id}/teaching/start")
    assert response.status_code == 200
    return material_id


async def in_quiz(client: httpx.AsyncClient, ai: ScriptedAi) -> int:
    """A material whose quiz started: the learner accepted the offer of the quiz."""
    material_id = await ready(client, ai)
    await send(client, material_id, "Strong.")
    await send(client, material_id, "Strong.")
    accepted = await client.post(OFFER.format(material_id), json={"accept": True})
    assert accepted.json()["state"] == "quiz"
    return material_id


async def taught(client: httpx.AsyncClient, ai: ScriptedAi) -> int:
    """A material whose teaching ended after every concept: the learner declined the offer."""
    material_id = await ready(client, ai)
    await send(client, material_id, "Strong.")
    await send(client, material_id, "Strong.")
    await client.post(OFFER.format(material_id), json={"accept": False})
    await send(client, material_id, "Strong.")
    states = await send(client, material_id, "Strong.")
    assert states[-1]["teaching"]["state"] == "ended"
    return material_id


async def view(client: httpx.AsyncClient, material_id: int) -> dict[str, Any]:
    return (await client.get(TEACHING.format(material_id))).json()


async def answer(
    client: httpx.AsyncClient, material_id: int, text: str, shown: dict[str, Any] | None = None
) -> httpx.Response:
    """Answers the open question of the quiz. A caller that has the newest view saves a request."""
    question = (shown or await view(client, material_id))["quiz"]["question"]
    return await client.post(
        QUIZ_ANSWERS.format(material_id), json={"question_id": question["id"], "text": text}
    )


def judge_tasks() -> list[asyncio.Task]:
    return [t for t in asyncio.all_tasks() if "_judge" in getattr(t.get_coro(), "__qualname__", "")]


async def view_once(
    client: httpx.AsyncClient, material_id: int, ready: Callable[[dict[str, Any]], bool]
) -> dict[str, Any]:
    """The first view that is ready. Only the API decides that.

    A view is slow, so it first gives the judge a moment to end, and does not ask in between.
    """
    async with asyncio.timeout(5):
        while True:
            if tasks := judge_tasks():
                await asyncio.wait(tasks, timeout=0.05)
            shown = await view(client, material_id)
            if ready(shown):
                return shown
            await asyncio.sleep(0.01)


async def settled(client: httpx.AsyncClient, material_id: int) -> dict[str, Any]:
    """The view once Suro reads no answer any more."""
    return await view_once(client, material_id, lambda shown: not shown["quiz"]["reading"])


async def until(condition: Callable[[], bool]) -> None:
    async with asyncio.timeout(5):
        while True:
            if condition():
                return
            await asyncio.sleep(0.01)


async def saved_answers(database: Database) -> list[QuizAnswer]:
    async with database.transaction() as db:
        return list((await db.scalars(select(QuizAnswer).order_by(QuizAnswer.id))).all())


async def mastery_records(database: Database) -> list[tuple[str, int]]:
    async with database.transaction() as db:
        return list((await db.execute(select(MasteryRecord.state, MasteryRecord.tries))).all())


def fail_record_verdict_once(
    monkeypatch: pytest.MonkeyPatch, records: str = "record_verdict"
) -> None:
    """Makes the database refuse the first save of a verdict. `records` names its function."""
    real = getattr(quiz_judging, records)
    failures = [refuse]

    async def record_verdict(*args: Any) -> None:
        if failures:
            failures.pop()(*args)
        await real(*args)

    monkeypatch.setattr(quiz_judging, records, record_verdict)


def report_failure_after_verdict_commit(
    monkeypatch: pytest.MonkeyPatch, database: Database, records: str = "record_verdict"
) -> list[Any]:
    """Makes the transaction that records a verdict report a failure after its commit.

    The list holds the arguments of each record of a verdict, and "reported" after the failure.
    """
    real_record, real_transaction = getattr(quiz_judging, records), database.transaction
    recorded: list[Any] = []

    async def record_verdict(*args: Any) -> None:
        recorded.append(args)
        await real_record(*args)

    @asynccontextmanager
    async def transaction(*, snapshot: bool = False) -> AsyncGenerator[AsyncSession]:
        async with real_transaction(snapshot=snapshot) as db:
            yield db
        # Only the transaction that recorded the verdict, once.
        if len(recorded) == 1 and recorded[0][0] is db:
            recorded.append("reported")
            raise OSError("The connection dropped after the commit.")

    monkeypatch.setattr(quiz_judging, records, record_verdict)
    monkeypatch.setattr(database, "transaction", transaction)
    return recorded
