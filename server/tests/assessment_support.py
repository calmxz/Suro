"""What the tests of the final assessment share."""

import json
from datetime import timedelta
from typing import Any

import httpx

from suro.database import Database
from suro.models import MasteryRecord
from suro.outside import AiReply, AiRequest
from tests.gap_support import answer_try, count_for_the_first_only, explain, tried
from tests.objective_support import know, take_quiz
from tests.quiz_support import judged, settled, view, view_once
from tests.refusal_support import concept_of, concepts_with
from tests.review_support import in_review
from tests.support import FixedClock, ScriptedAi, ai_reply, concept, objective, split_json
from tests.teaching_support import events, rows, said

START_ASSESSMENT = "/api/materials/{}/assessment/start"
ASSESSMENT_ANSWERS = "/api/materials/{}/assessment/answers"
ASSESSMENT_READ_AGAIN = "/api/materials/{}/assessment/read-again"
CHECK = "/api/materials/{}/assessment/check"

# O1 has a fact and a procedure. O2 has an idea, and an idea with no quiz question.
SPLIT = split_json(
    [
        objective(
            "O1",
            [
                concept("C1", "fact_or_definition", pages=[2]),
                concept("C2", "procedure_or_calculation", pages=[3]),
            ],
        ),
        objective("O2", [concept("C3", pages=[4]), concept("C4", pages=[5]) | {"questions": []}]),
    ]
)
# What the question writer writes for each objective: its concepts in order, and what each asks.
O1_ASKS = {"C1": ["use"], "C2": ["use", "why"]}
O2_ASKS = {"C3": ["use"], "C4": ["use"]}


PROBE = judged("probe", "Your answer did not name the city.", hint="Which city?")
# What the call for the one more question on C3 gets of the answer to the first one.
MISSED_ON_C3 = {
    "concept_id": "C1",
    "asks": "use",
    "question": "New use question 1 on C3?",
    "mastery_criterion": "The criterion of use 1 on C3.",
    "reason": "Your answer did not name the city.",
}


def question(name: str, asks: str, number: int, id_: str, **fields: str) -> dict[str, str]:
    """A question of the writer. The first one on a concept is number 1."""
    return {
        "concept_id": id_,
        "asks": asks,
        "question": f"New {asks} question {number} on {name}?",
        "short_answer": f"The answer to {asks} {number} on {name}.",
        "mastery_criterion": f"The criterion of {asks} {number} on {name}.",
    } | fields


def written(asks: dict[str, list[str]], number: int = 1) -> AiReply:
    """The reply of the question writer. It names the concepts of its call C1, C2, and so on."""
    questions = [
        question(name, kind, number, f"C{position}")
        for position, (name, kinds) in enumerate(asks.items(), 1)
        for kind in kinds
    ]
    return ai_reply(json.dumps({"questions": questions}))


def write_asked(request: AiRequest, prefix: str = "Concept ") -> AiReply:
    """What the question writer writes for a request: the next question of each kind.

    It leaves the prefix out of the names of the concepts.
    """
    text = writer_text(request)
    already = text.split("The questions that the learner already got", 1)[1]
    questions = []
    for c in concepts_asked(text):
        name = c["name"].removeprefix(prefix)
        for asks in c["questions_to_write"]:
            number = 1
            while f"New {asks} question {number} on {name}?" in already:
                number += 1
            questions.append(question(name, asks, number, c["id"]))
    return ai_reply(json.dumps({"questions": questions}))


def writer_text(request: AiRequest) -> str:
    return request.messages[0]["content"][-1]["text"]


def missed_in(request: AiRequest) -> list[dict[str, str]]:
    """The answers that were on the way, in a request to the question writer."""
    _, *found = writer_text(request).split("The answers that were on the way, as JSON:\n")
    return json.loads(found[0].split("\n\nRules", 1)[0]) if found else []


def writer_requests(ai: ScriptedAi) -> list[AiRequest]:
    return [request for request in ai.requests if request.job == "question_writer"]


def concepts_asked(text: str) -> list[dict[str, Any]]:
    """The concepts in the text of a request to the question writer."""
    return json.loads(text.split("each one:\n", 1)[1].split("\n\nWhat each", 1)[0])


async def quizzed_all(
    client: httpx.AsyncClient, ai: ScriptedAi, *quiz: str | AiReply, split: str = SPLIT
) -> int:
    """A material whose every objective had its quiz, with these verdicts and then move ons.

    The final assessment comes next, and each answer in it gets a move on.
    """
    verdicts = [judged(v, f"The reason of a {v}.") if isinstance(v, str) else v for v in quiz]
    ai.scripts["judge"] = [*verdicts, judged()]
    ai.scripts.setdefault("tutor", [said()])
    ai.scripts["question_writer"] = [write_asked]
    material_id = await in_review(client, ai, split)
    for title in [o["title"].removeprefix("Objective ") for o in json.loads(split)["objectives"]]:
        assert (await know(client, material_id, title)).status_code == 200
        await take_quiz(client, material_id)
    ai.scripts["judge"] = [judged()]
    return material_id


async def ask_start(client: httpx.AsyncClient, material_id: int, **kw: Any) -> httpx.Response:
    return await client.post(START_ASSESSMENT.format(material_id), **kw)


async def start(client: httpx.AsyncClient, material_id: int) -> dict[str, Any]:
    """Starts the final assessment on the next objective. It gives the view."""
    response = await ask_start(client, material_id)
    assert response.status_code == 200, response.text
    [event] = events(response)
    assert event["type"] == "replied", event
    return event["teaching"]


async def reply_to(
    client: httpx.AsyncClient,
    material_id: int,
    text: str = "My answer.",
    shown: dict[str, Any] | None = None,
    **kw: Any,
) -> httpx.Response:
    """Answers the open question of the final assessment, or no question when there is none."""
    asked = (shown or await view(client, material_id))["assessment"]["question"] or {"id": 0}
    body = {"question_id": asked["id"], "text": text}
    return await client.post(ASSESSMENT_ANSWERS.format(material_id), json=body, **kw)


async def once_read(client: httpx.AsyncClient, material_id: int) -> dict[str, Any]:
    """The view once Suro reads no answer of the final assessment, and writes no question."""

    def at_rest(shown: dict[str, Any]) -> bool:
        now = shown["assessment"]
        return not now["reading"] and now["writing_lost_at"] is None

    return await view_once(client, material_id, at_rest)


async def take_part(
    client: httpx.AsyncClient, ai: ScriptedAi, material_id: int, *verdicts: str | AiReply
) -> tuple[list[str], dict[str, Any]]:
    """Starts the next objective, and answers until no question is open.

    The verdicts are those of the answers in order, and each later one is a move on. It gives the
    questions in order, and the view after them.
    """
    shown = await start(client, material_id)
    return await answer_on(client, ai, material_id, shown, *verdicts)


async def answer_on(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    material_id: int,
    shown: dict[str, Any],
    *verdicts: str | AiReply,
) -> tuple[list[str], dict[str, Any]]:
    left = list(verdicts)
    asked = []
    while shown["assessment"]["question"] is not None:
        verdict = left.pop(0) if left else "move_on"
        reply = (
            judged(verdict, f"The full reason of a {verdict}.", hint=f"Hint: {verdict}.")
            if isinstance(verdict, str)
            else verdict
        )
        ai.scripts["judge"] = [reply]
        asked.append(shown["turns"][-1]["text"])
        assert (await reply_to(client, material_id, shown=shown)).status_code == 200
        shown = await once_read(client, material_id)
    assert left == []
    return asked, shown


async def assessed(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    clock: FixedClock,
    material_id: int,
    *verdicts: str | AiReply,
    o2: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Takes the whole final assessment, with these verdicts on O1. Every later one is a move on."""
    clock.time += timedelta(minutes=1)
    await take_part(client, ai, material_id, *verdicts)
    clock.time += timedelta(minutes=1)
    _, shown = await take_part(client, ai, material_id, *o2)
    clock.time += timedelta(minutes=1)
    return shown


async def ask_check(
    client: httpx.AsyncClient, material_id: int, name: str, **kw: Any
) -> httpx.Response:
    concept_id = concept_of(await view(client, material_id), name)["id"]
    return await client.post(CHECK.format(material_id), json={"concept_id": concept_id}, **kw)


def can_check(shown: dict[str, Any]) -> list[str]:
    return concepts_with(shown, "can_check")


async def new_try(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    material_id: int,
    verdict: str | AiReply,
    text: str | None = None,
    *,
    for_one_in: Database | None = None,
) -> dict[str, Any]:
    """The learner gets the question of a new try on the concept in work, and answers it.

    With a database, the question counts for one question only, as one from before ADR 0034.
    """
    ai.scripts["tutor"] = [tried()]
    replied = (await explain(client, material_id, text))[-1]
    assert replied["type"] == "replied"
    if for_one_in is not None:
        await count_for_the_first_only(for_one_in)
    ai.scripts["judge"] = [
        judged(verdict, f"The try reason of a {verdict}.", hint=f"Try hint: {verdict}.")
        if isinstance(verdict, str)
        else verdict
    ]
    answered = await answer_try(client, material_id, "My answer.", replied["teaching"])
    assert answered.status_code == 200
    return await settled(client, material_id)


async def on_c3(client: httpx.AsyncClient, ai: ScriptedAi, *quiz: str | AiReply) -> int:
    """A material whose first objective is done. C3 is open, and C4 comes after it.

    The quizzes had these verdicts, and then move ons.
    """
    material_id = await quizzed_all(client, ai, *quiz)
    await take_part(client, ai, material_id)
    await start(client, material_id)
    return material_id


async def probed(client: httpx.AsyncClient, ai: ScriptedAi, material_id: int) -> dict[str, Any]:
    """C4 gets a move on, and the answer on C3 is on the way. Then the one more question comes."""
    ai.scripts["judge"] = [PROBE]
    await reply_to(client, material_id, "It was in the north.")
    await once_read(client, material_id)
    ai.scripts["judge"] = [judged()]
    await reply_to(client, material_id)
    return await once_read(client, material_id)


async def recorded(database: Database) -> int:
    """How many concepts the final assessment decided."""
    return sum(r.assessed_at is not None for r in await rows(database, MasteryRecord))
