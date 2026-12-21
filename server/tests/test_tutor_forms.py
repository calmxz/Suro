from dataclasses import replace
from decimal import Decimal

import httpx
import pytest

from suro.database import Database
from suro.outside import (
    Attempt,
    OutsideServices,
)
from suro.outside.storage import LocalStorage
from suro.tutor import Rating, TutorForm
from tests.support import (
    FixedClock,
    ScriptedAi,
    ledger_lines,
    open_client,
)
from tests.teaching_support import (
    START,
    TEACHING,
    learner_words,
    note_of,
    rated,
    ready_material,
    said,
    saved_turns,
    send,
    started,
    tutor_requests,
)


async def test_an_answer_to_a_practice_question_is_rated_first_then_answered_with_codes_move(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [said()]
    ai.scripts["tutor_rating"] = rated("weak")
    ai.scripts["tutor_move"] = [said("Here it is again, in another way.")]
    material_id = await started(client, ai)
    replied = await send(client, material_id, "A weak answer.")
    shown = (await client.get(TEACHING.format(material_id))).json()

    rating, move = tutor_requests(ai)[1:]
    assert (rating.job, move.job) == ("tutor_rating", "tutor_move")
    assert learner_words(rating) == "A weak answer."
    assert "Rate the message above" in note_of(rating)
    assert move.messages[:-2] == rating.messages
    assert 'explain "Concept C1" again in a different way' in note_of(move)
    assert replied[-1]["message"] == "Here it is again, in another way."
    assert [turn["text"] for turn in shown["turns"]][1:] == [
        "A weak answer.",
        "Here it is again, in another way.",
    ]
    assert [line.job for line in await ledger_lines(empty_database)][-2:] == [
        "tutor_rating",
        "tutor_move",
    ]


@pytest.mark.parametrize(
    ("rating", "tells"),
    [
        ("weak", "First tell the learner, in one or two sentences, what in the answer was right"),
        ("strong", "First tell the learner so in one sentence, and correct any detail"),
        ("none", "Respond to the learner's message above"),
    ],
)
async def test_the_note_of_the_move_asks_to_speak_to_the_learner_about_their_message(
    client: httpx.AsyncClient, ai: ScriptedAi, rating: Rating, tells: str
) -> None:
    ai.scripts["tutor"] = [said()]
    ai.scripts["tutor_rating"] = rated(rating)
    ai.scripts["tutor_move"] = [said()]
    material_id = await started(client, ai)

    await send(client, material_id, "An answer.")

    move = tutor_requests(ai)[-1]
    assert move.job == "tutor_move"
    assert tells in note_of(move)
    assert 'Write to the learner as "you".' in note_of(move)


async def test_a_message_while_no_practice_question_is_open_gets_one_call(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [said(asks=False)]
    material_id = await started(client, ai)

    replied = await send(client, material_id, "A question of mine.")

    assert [r.job for r in tutor_requests(ai)] == ["tutor", "tutor"]
    assert 'stay on the concept "Concept C1"' in note_of(tutor_requests(ai)[-1])
    assert replied[-1]["type"] == "replied"


async def test_a_failed_move_call_adds_nothing_and_counts_each_paid_call_once(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [said()]
    ai.scripts["tutor_rating"] = rated("weak")
    ai.scripts["tutor_move"] = [ConnectionError("The network is down."), said("Again.")]
    material_id = await started(client, ai)
    failed = await send(client, material_id, "A weak answer.")
    kept = len(await saved_turns(empty_database))
    again = await send(client, material_id, "A weak answer, again.")

    assert failed[-1] == {
        "type": "failed",
        "detail": "Suro's reply broke off. Send your message again.",
    }
    assert kept == 2
    assert again[-1]["message"] == "Again."
    assert [line.job for line in await ledger_lines(empty_database)][-5:] == [
        "tutor",
        "tutor_rating",
        "tutor_move",
        "tutor_rating",
        "tutor_move",
    ]
    # The next rating starts from the conversation before the failed reply.
    assert len(tutor_requests(ai)[3].messages) == 3
    assert len(await saved_turns(empty_database)) == 6


async def test_the_advisor_setting_puts_the_tool_in_every_request_of_its_conversation(
    empty_database: Database, ai: ScriptedAi, clock: FixedClock, storage: LocalStorage
) -> None:
    ai.scripts["tutor+advisor"] = [said()]
    ai.scripts["tutor_rating+advisor"] = rated("weak")
    ai.scripts["tutor_move+advisor"] = [said()]
    outside = OutsideServices(ai=ai, clock=clock, storage=storage)
    async with open_client(empty_database, outside, TutorForm(advisor=True)) as client:
        material_id = await ready_material(client, ai)
        await client.post(START.format(material_id))
    # A later start of the server with the advisor off does not change the conversation.
    async with open_client(empty_database, outside, TutorForm(advisor=False)) as client:
        await send(client, material_id, "Energy.")

    requests = tutor_requests(ai)
    advisor = {
        "type": "advisor_20260301",
        "name": "advisor",
        "model": "claude-opus-5-5",
        "max_tokens": 2048,
        "max_uses": 1,
    }
    assert [r.tools for r in requests] == [(advisor,)] * 3
    assert [r.job for r in requests] == [
        "tutor+advisor",
        "tutor_rating+advisor",
        "tutor_move+advisor",
    ]


async def test_the_tokens_of_the_advisor_count_at_the_advisors_price(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    attempts = [
        Attempt("claude-sonnet-5-5", 100_000, 1_000, 0, 0),
        Attempt("claude-opus-5-5", 100_000, 2_000, 0, 0),
    ]
    ai.scripts["tutor"] = [replace(said(), attempts=attempts)]

    await started(client, ai)

    [line] = await ledger_lines(empty_database, "tutor")
    # Sonnet 5.5: 100,000 x $2 + 1,000 x $10. Opus 5.5: 100,000 x $4 + 2,000 x $20. A million each.
    assert line.cost == Decimal("0.65")
