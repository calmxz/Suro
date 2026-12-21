from dataclasses import replace
from decimal import Decimal

import httpx

from suro.database import Database
from suro.outside import (
    Attempt,
    OutsideServices,
)
from suro.outside.storage import LocalStorage
from suro.tutor import TutorForm
from tests.compare_forms import Answer, compare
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
    ready_material,
    said,
    saved_turns,
    send,
    started,
    tutor_requests,
)


async def test_the_two_call_form_rates_first_and_writes_the_words_for_codes_move(
    empty_database: Database, ai: ScriptedAi, clock: FixedClock, storage: LocalStorage
) -> None:
    ai.scripts["tutor"] = [said()]
    ai.scripts["tutor_rating"] = [said("", rating="weak", asks=False)]
    ai.scripts["tutor_move"] = [said("Here it is again, in another way.")]
    outside = OutsideServices(ai=ai, clock=clock, storage=storage)
    async with open_client(empty_database, outside, TutorForm(two_calls=True)) as client:
        material_id = await started(client, ai)
        replied = await send(client, material_id, "A weak answer.")
        shown = (await client.get(TEACHING.format(material_id))).json()

    rating, move = tutor_requests(ai)[1:]
    assert (rating.job, move.job) == ("tutor_rating", "tutor_move")
    assert learner_words(rating) == "A weak answer."
    assert "Rate the message above" in note_of(rating)
    assert move.messages[:-2] == rating.messages
    assert 'weak. Explain "Concept C1" again in a different way' in note_of(move)
    assert replied[-1]["message"] == "Here it is again, in another way."
    assert [turn["text"] for turn in shown["turns"]][1:] == [
        "A weak answer.",
        "Here it is again, in another way.",
    ]
    assert [line.job for line in await ledger_lines(empty_database)][-2:] == [
        "tutor_rating",
        "tutor_move",
    ]


async def test_a_failed_move_call_adds_nothing_and_counts_each_paid_call_once(
    empty_database: Database, ai: ScriptedAi, clock: FixedClock, storage: LocalStorage
) -> None:
    ai.scripts["tutor"] = [said()]
    ai.scripts["tutor_rating"] = [said("", rating="weak", asks=False)]
    ai.scripts["tutor_move"] = [ConnectionError("The network is down."), said("Again.")]
    outside = OutsideServices(ai=ai, clock=clock, storage=storage)
    async with open_client(empty_database, outside, TutorForm(two_calls=True)) as client:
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
    outside = OutsideServices(ai=ai, clock=clock, storage=storage)
    async with open_client(empty_database, outside, TutorForm(advisor=True)) as client:
        material_id = await ready_material(client, ai)
        await client.post(START.format(material_id))
    # A later start of the server with the advisor off does not change the conversation.
    async with open_client(empty_database, outside, TutorForm(advisor=False)) as client:
        await send(client, material_id, "Energy.")

    first, second = tutor_requests(ai)
    advisor = {
        "type": "advisor_20260301",
        "name": "advisor",
        "model": "claude-opus-5-5",
        "max_tokens": 2048,
        "max_uses": 1,
    }
    assert first.tools == second.tools == (advisor,)
    assert first.job == second.job == "tutor+advisor"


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


async def test_the_comparison_asks_both_forms_about_one_answer_and_saves_no_turn(
    empty_database: Database, ai: ScriptedAi, clock: FixedClock, storage: LocalStorage
) -> None:
    ai.scripts["tutor"] = [said(), said("Right. Next: C2.", rating="strong")]
    ai.scripts["tutor_rating"] = [said("", rating="weak", asks=False)]
    ai.scripts["tutor_move"] = [said("Here it is again, in another way.")]
    outside = OutsideServices(ai=ai, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await started(client, ai)
    answer = Answer(kind="between", text="Energy, I think.")

    results = [r async for r in compare(empty_database, outside, material_id, [answer])]

    assert [(r["form"], r["rating"], r["message"]) for r in results] == [
        ("one_call", "strong", "Right. Next: C2."),
        ("two_calls", "weak", "Here it is again, in another way."),
    ]
    assert {r["question"] for r in results} == {"Cells make energy. What do cells make?"}
    assert [r["jobs"] for r in results] == [["tutor"], ["tutor_rating", "tutor_move"]]
    one_call, rating, move = tutor_requests(ai)[1:]
    assert learner_words(one_call) == learner_words(rating) == "Energy, I think."
    assert move.messages[:-2] == rating.messages
    assert len(await saved_turns(empty_database)) == 2


async def test_the_comparison_keeps_the_result_of_a_form_whose_paid_call_fails(
    empty_database: Database, ai: ScriptedAi, clock: FixedClock, storage: LocalStorage
) -> None:
    ai.scripts["tutor"] = [said()]
    ai.scripts["tutor_rating"] = [said("", rating="weak", asks=False)]
    ai.scripts["tutor_move"] = [ConnectionError("The network is down.")]
    outside = OutsideServices(ai=ai, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await started(client, ai)
    answer = Answer(kind="wrong", text="Water.")

    results = [r async for r in compare(empty_database, outside, material_id, [answer])]

    assert [(r["form"], r.get("failed"), r["jobs"]) for r in results] == [
        ("one_call", None, ["tutor"]),
        ("two_calls", "ConnectionError", ["tutor_rating", "tutor_move"]),
    ]
