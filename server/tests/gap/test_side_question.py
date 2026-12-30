"""The learner asks Suro something while the question of a new try is open: see ADR 0035."""

import asyncio
import json
import uuid
from datetime import timedelta
from typing import Any

import httpx
import pytest

from suro.database import Database
from suro.gap import open_try
from suro.outside import BROKEN_OFF, OutsideServices
from suro.outside.storage import LocalStorage
from suro.teaching import teaching
from tests.assessment_support import quizzed_all, take_part
from tests.gap_support import (
    ASK,
    GAP_ANSWERS,
    LATER,
    TRY_CRITERION,
    TRY_QUESTION,
    answer_try,
    ask_first,
    ask_side,
    at_try_question,
    explain,
    later,
    quizzed,
    side_reply,
    tried,
    try_questions,
    work,
)
from tests.quiz_support import REFUSED, judge_requests, judged, saved_answers, settled, view
from tests.refusal_support import again
from tests.support import (
    FixedClock,
    HeldAi,
    ScriptedAi,
    Streamed,
    ai_reply,
    give_text,
    ledger_lines,
    open_client,
    spend,
)
from tests.teaching_support import (
    handoff,
    note_of,
    saved_turns,
    tutor_json,
    tutor_requests,
)

SIDE = "What does fuel mean here?"
SIDE_REPLY = "Fuel is what a cell uses up."


def standing(shown: dict[str, Any]) -> dict[str, Any]:
    """What a side question must not move: the state, the try, the verdicts, and the panel."""
    return {name: shown[name] for name in ("state", "gap", "quiz", "objectives")}


async def test_a_side_question_gets_a_reply_and_moves_nothing_of_the_try(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await at_try_question(client, ai)
    before = await view(client, material_id)
    answers, judged = len(await saved_answers(empty_database)), len(judge_requests(ai))
    ai.scripts["tutor"] = [side_reply(SIDE_REPLY)]

    replied = await ask_first(client, material_id, SIDE)

    after = replied[-1]["teaching"]
    assert [t["text"] for t in after["turns"][-2:]] == [SIDE, SIDE_REPLY]
    assert standing(after) == standing(before)
    assert after["gap"]["question"] == TRY_QUESTION
    assert len(await saved_answers(empty_database)) == answers
    assert len(judge_requests(ai)) == judged


async def test_an_answer_after_two_side_questions_counts_as_the_same_try(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await at_try_question(client, ai)
    ai.scripts["tutor"] = [side_reply("One."), side_reply("Two.")]
    for text in (SIDE, "And what is energy?"):
        assert (await ask_first(client, material_id, text))[-1]["type"] == "replied"

    await answer_try(client, material_id, "It makes less.")
    shown = await settled(client, material_id)

    [saved] = [a for a in await saved_answers(empty_database) if a.try_question_id is not None]
    assert (saved.try_number, saved.verdict, saved.answer) == (2, "move_on", "It makes less.")
    assert shown["state"] == "results"


async def test_the_tutor_gets_the_open_question_and_what_it_must_not_give_away(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await at_try_question(client, ai)
    ai.scripts["tutor"] = [side_reply()]

    await ask_first(client, material_id, SIDE)

    request = tutor_requests(ai)[-1]
    assert request.messages[-1]["content"][0]["text"] == json.dumps({"learner_message": SIDE})
    note = note_of(request)
    assert json.dumps(TRY_QUESTION) in note
    assert json.dumps(TRY_CRITERION) in note
    assert "Never give away the answer to the open question" in note


async def test_a_reply_that_fills_the_fields_of_a_new_try_creates_no_question(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await at_try_question(client, ai)
    before = await view(client, material_id)
    ai.scripts["tutor"] = [tried(SIDE_REPLY, "Another question?")]

    replied = await ask_first(client, material_id, SIDE)

    after = replied[-1]["teaching"]
    assert after["turns"][-1]["text"] == SIDE_REPLY
    assert standing(after) == standing(before)
    assert [q.question for q in await try_questions(empty_database)] == [TRY_QUESTION]


async def test_a_side_question_works_on_a_question_in_place_of_a_refused_one(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai, [REFUSED, *[judged()] * 6])
    ai.scripts["tutor"] = [tried(), side_reply(SIDE_REPLY)]
    await again(client, material_id, "C1")

    replied = await ask_first(client, material_id, SIDE)

    shown = replied[-1]["teaching"]
    assert (shown["state"], shown["gap"]["try_number"]) == ("gap_question", 1)
    assert shown["turns"][-1]["text"] == SIDE_REPLY


async def test_a_side_question_works_on_a_new_try_after_the_final_assessment(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai, "probe")
    clock.time += timedelta(minutes=1)
    await take_part(client, ai, material_id, "reteach")
    clock.time += timedelta(minutes=1)
    await work(client, material_id, "Concept C1")
    ai.scripts["tutor"] = [tried(), side_reply(SIDE_REPLY)]
    await explain(client, material_id, None)
    before = await view(client, material_id)

    replied = await ask_first(client, material_id, SIDE)

    after = replied[-1]["teaching"]
    assert after["turns"][-1]["text"] == SIDE_REPLY
    assert standing(after) == standing(before)


FAILURES = {
    "refused": (
        ai_reply(stop_reason="refusal", refusal_category="bio"),
        (
            "Suro cannot reply to this question. Ask it in other words with \u201cAsk Suro "
            "first\u201d, or answer the question of this try."
        ),
    ),
    "broken off": (
        Streamed(['{"message": "Foo'], ai_reply("", stop_reason=BROKEN_OFF)),
        "Suro's reply broke off. Ask it again with \u201cAsk Suro first\u201d.",
    ),
    "cut off": (
        ai_reply(tutor_json()[:20], stop_reason="max_tokens"),
        (
            "Suro's reply grew too long and stopped. Ask for less at once with \u201cAsk Suro "
            "first\u201d."
        ),
    ),
}


@pytest.mark.parametrize(("reply", "detail"), FAILURES.values(), ids=FAILURES.keys())
async def test_a_side_question_whose_reply_fails_uses_no_try_and_leaves_the_question_open(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, reply: Any, detail: str
) -> None:
    material_id = await at_try_question(client, ai)
    before = await view(client, material_id)
    turns = len(await saved_turns(empty_database))
    lines = len(await ledger_lines(empty_database, "tutor"))
    ai.scripts["tutor"] = [reply, side_reply(SIDE_REPLY)]

    failed = await ask_first(client, material_id, SIDE)
    after = await view(client, material_id)
    saved = len(await saved_turns(empty_database))
    asked_again = await ask_first(client, material_id, SIDE)

    assert failed[-1] == {"type": "failed", "detail": detail}
    # The panel would show a concept that is unavailable.
    assert standing(after) == standing(before)
    assert saved == turns
    # The box gets the text back after a reload.
    assert after["failed_message"] == SIDE
    assert asked_again[-1]["type"] == "replied"
    assert len(await ledger_lines(empty_database, "tutor")) == lines + 2


async def test_the_text_of_a_failed_side_question_does_not_come_back_at_another_question(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await at_try_question(client, ai)
    ai.scripts["tutor"] = [ai_reply("", stop_reason=BROKEN_OFF)]
    await ask_first(client, material_id, SIDE)

    await later(client, material_id)

    assert (await view(client, material_id))["failed_message"] is None


async def test_a_side_question_is_refused_when_the_budget_is_used_up(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await at_try_question(client, ai)
    before = await view(client, material_id)
    asked = len(ai.requests)
    await spend(empty_database, "20", clock.time)

    refused = await ask_side(client, material_id, SIDE)

    assert refused.status_code == 429
    assert teaching.USED_UP in refused.json()["detail"]
    assert len(ai.requests) == asked
    assert await view(client, material_id) == before


@pytest.mark.parametrize("moved", ["left", "answered", "other question"])
async def test_a_side_question_at_a_question_that_is_not_open_any_more_saves_nothing(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, moved: str
) -> None:
    material_id = await at_try_question(client, ai)
    old_tab = await view(client, material_id)
    if moved == "left":
        await later(client, material_id)
    else:
        ai.scripts["judge"] = [REFUSED]
        await answer_try(client, material_id, "It makes less.")
        await settled(client, material_id)
    if moved == "other question":
        ai.scripts["tutor"] = [tried(question="What does a cell need?")]
        await again(client, material_id, "C1")
    turns, asked = len(await saved_turns(empty_database)), len(ai.requests)

    refused = await ask_side(client, material_id, SIDE, old_tab)

    words = open_try.ASKED_AT_OTHER if moved == "other question" else open_try.NO_OPEN_QUESTION
    assert (refused.status_code, refused.json()["detail"]) == (409, words)
    assert (len(await saved_turns(empty_database)), len(ai.requests)) == (turns, asked)


@pytest.mark.parametrize(("text", "status"), [("  ", 400), ("a" * 5001, 413)])
async def test_an_empty_or_too_long_side_question_is_refused(
    client: httpx.AsyncClient, ai: ScriptedAi, text: str, status: int
) -> None:
    material_id = await at_try_question(client, ai)
    asked = len(ai.requests)

    refused = await ask_side(client, material_id, text)

    assert (refused.status_code, len(ai.requests)) == (status, asked)


async def test_a_side_question_that_arrives_again_is_paid_once(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await at_try_question(client, ai)
    ai.scripts["tutor"] = [side_reply(SIDE_REPLY)]
    question_id = (await view(client, material_id))["gap"]["question_id"]
    body, headers = {"question_id": question_id, "text": SIDE}, {"Message-Id": str(uuid.uuid4())}
    asked = len(ai.requests)

    replies = await asyncio.gather(
        *(client.post(ASK.format(material_id), json=body, headers=headers) for _ in range(2))
    )
    # Also after the learner answered the question.
    await answer_try(client, material_id, "It makes less.")
    await settled(client, material_id)
    late = await client.post(ASK.format(material_id), json=body, headers=headers)

    for reply in (*replies, late):
        end = json.loads(reply.text.splitlines()[-1])
        assert end["type"] == "replied"
        assert [t["text"] for t in end["teaching"]["turns"]].count(SIDE) == 1
    assert [r.job for r in ai.requests[asked:]] == ["tutor", "judge"]


async def test_after_a_pause_the_side_question_still_shows_and_the_tutor_knows_the_open_question(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await at_try_question(client, ai)
    ai.scripts["tutor"] = [side_reply(SIDE_REPLY), side_reply("More.")]
    await ask_first(client, material_id, SIDE)
    await later(client, material_id)
    clock.time += timedelta(hours=2)

    await work(client, material_id, "Concept C1")
    shown = await view(client, material_id)
    replied = await ask_first(client, material_id, "So what is the answer?")

    assert (shown["state"], shown["gap"]["question"]) == ("gap_question", TRY_QUESTION)
    assert {SIDE, SIDE_REPLY} <= {t["text"] for t in shown["turns"]}
    request = tutor_requests(ai)[-1]
    assert "comes back after a pause" in handoff(request)
    assert SIDE_REPLY in handoff(request)
    assert json.dumps(TRY_QUESTION) in note_of(request)
    assert replied[-1]["teaching"]["gap"] == shown["gap"]


async def test_an_answer_and_a_leave_are_refused_while_suro_replies_to_a_side_question(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi()
    held.release.set()
    async with open_client(
        empty_database, OutsideServices(ai=held, clock=clock, storage=storage)
    ) as client:
        material_id = await at_try_question(client, held)
        held.scripts["tutor"] = [side_reply(SIDE_REPLY)]
        held.asked.clear()
        held.release.clear()
        asking = asyncio.create_task(ask_first(client, material_id, SIDE))
        async with asyncio.timeout(5):
            await held.asked.wait()
        answered = await answer_try(client, material_id, "It makes less.")
        left = await client.post(LATER.format(material_id))
        during = await view(client, material_id)
        held.release.set()
        replied = await asking
        accepted = await answer_try(client, material_id, "It makes less.")
        await settled(client, material_id)

    assert (answered.status_code, answered.json()["detail"]) == (409, open_try.STILL_REPLYING)
    assert left.status_code == 409
    assert during["writing_message"] == SIDE
    # The paid reply is saved.
    assert replied[-1]["teaching"]["turns"][-1]["text"] == SIDE_REPLY
    assert accepted.status_code == 200


async def test_an_answer_and_a_side_question_at_once_never_lose_a_paid_reply(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await at_try_question(client, ai)
    question_id = (await view(client, material_id))["gap"]["question_id"]
    ai.scripts["tutor"] = [side_reply(SIDE_REPLY)]
    asked = len(ai.requests)

    side, answered = await asyncio.gather(
        client.post(ASK.format(material_id), json={"question_id": question_id, "text": SIDE}),
        client.post(
            GAP_ANSWERS.format(material_id), json={"question_id": question_id, "text": "Less."}
        ),
    )
    shown = await settled(client, material_id)

    # The first one wins, and the other one is refused, or it comes after the end of the first one.
    assert 200 in (side.status_code, answered.status_code)
    paid = [r.job for r in ai.requests[asked:]].count("tutor")
    assert [t["text"] for t in shown["turns"]].count(SIDE_REPLY) == paid


async def test_an_answer_of_a_try_does_not_wait_for_the_reading_of_another_material(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi("split")
    held.release.set()
    async with open_client(
        empty_database, OutsideServices(ai=held, clock=clock, storage=storage)
    ) as client:
        material_id = await at_try_question(client, held)
        held.asked.clear()
        held.release.clear()
        reading = asyncio.create_task(give_text(client, "Another one."))
        async with asyncio.timeout(5):
            await held.asked.wait()
        answered = await answer_try(client, material_id, "It makes less.")
        held.release.set()
        await reading

    assert answered.status_code == 200
