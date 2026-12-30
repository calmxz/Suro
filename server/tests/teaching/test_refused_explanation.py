"""A refused explanation makes its concept unavailable, and Suro goes on with the next one."""

from datetime import timedelta

import httpx

from suro.database import Database
from suro.models import Concept
from suro.outside import BROKEN_OFF
from tests.objective_support import know
from tests.quiz_support import REFUSED, answer, in_quiz, ready, view
from tests.refusal_support import concept_of, quiz_questions, states
from tests.review_support import O2, ask_change, change_json, in_review, kept
from tests.support import FixedClock, ScriptedAi, Streamed, ai_reply, in_pieces, ledger_lines
from tests.teaching_support import (
    OFFER,
    START,
    events,
    handoff,
    note_of,
    rated,
    rows,
    said,
    send,
    start_ended,
    tutor_requests,
)

BROKEN = ai_reply("", stop_reason=BROKEN_OFF)


def notice(*names: str) -> str:
    """What the learner reads about concepts that Suro could not explain."""
    listed = " and ".join(f"\u201cConcept {name}\u201d" for name in names)
    return (
        f"Suro cannot explain {listed} now, so it goes on without that. You can ask for it again "
        "after the teaching."
    )


async def test_a_refused_first_explanation_opens_the_next_concept_in_the_same_reply(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [REFUSED, said("Here is C2.")]

    material_id = await ready(client, ai)
    shown = await view(client, material_id)

    assert ai.jobs().count("tutor") == 2
    assert shown["state"] == "teaching"
    assert shown["turns"] == [
        {"role": "tutor", "text": notice("C1")},
        {"role": "tutor", "text": "Here is C2."},
    ]
    assert states(shown) == ["unavailable", "not_asked", "not_asked", "not_asked"]
    # The second request is no copy of the refused one: it asks for the next concept.
    second = handoff(tutor_requests(ai)[1])
    assert 'explain the concept "Concept C2"' in second
    assert 'Suro cannot explain these: "Concept C1".' in second


async def test_the_text_of_a_refused_explanation_goes_and_the_next_concept_comes(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await ready(client, ai)
    partial = Streamed(['{"message": "Partial'], REFUSED)
    ai.scripts["tutor_move"] = [partial, said("Here is C3.")]

    shown = await send(client, material_id, "Strong.")

    types = [e["type"] for e in shown]
    assert types.index("restarted") == 1
    assert shown[0]["text"] == "Partial"
    assert shown[1]["text"] == notice("C2")
    after = shown[-1]["teaching"]
    assert [t["text"] for t in after["turns"][-3:]] == ["Strong.", notice("C2"), "Here is C3."]
    assert states(after) == ["not_asked", "unavailable", "not_asked", "not_asked"]
    # The next answer is on C3.
    ai.scripts["tutor_rating"] = rated("weak")
    await send(client, material_id, "Weak.")
    assert '"Concept C3"' in note_of(tutor_requests(ai)[-1])


async def test_two_refused_concepts_in_a_row_make_two_more_calls_and_one_notice(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await ready(client, ai)
    ai.scripts["tutor_move"] = [REFUSED, REFUSED, said("Here is C4.")]

    after = (await send(client, material_id, "Strong."))[-1]["teaching"]

    assert ai.jobs().count("tutor_move") == 3
    assert after["turns"][-2]["text"] == notice("C2", "C3")
    assert states(after) == ["not_asked", "unavailable", "unavailable", "not_asked"]


async def test_after_the_last_concept_is_refused_the_teaching_ends_and_the_quiz_leaves_it_out(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [REFUSED, said()]
    material_id = await ready(client, ai)
    # C2 is taught, C3 is refused, C4 is taught.
    ai.scripts["tutor_move"] = [REFUSED, said("Here is C4."), said("All done.", asks=False)]
    await send(client, material_id, "Strong.")
    await client.post(OFFER.format(material_id), json={"accept": False})
    ended = (await send(client, material_id, "Strong."))[-1]["teaching"]

    assert (ended["state"], ended["turns"][-1]["text"]) == ("ended", "All done.")
    asked = await quiz_questions(client, material_id)

    assert asked == [
        "Question 1 on C2?",
        "Question 2 on C2?",
        "Question 1 on C4?",
        "Question 2 on C4?",
    ]
    after = await view(client, material_id)
    assert after["state"] == "results"
    assert after["next"]["title"] == "Objective O2"
    # An unavailable concept does not count.
    assert (after["objectives"][0]["explained"], after["objectives"][0]["concept_count"]) == (2, 2)


async def test_the_tutor_never_says_that_every_concept_was_taught_after_a_refusal(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await ready(client, ai)
    # C2 is refused. C3 and C4 are taught.
    ai.scripts["tutor_move"] = [REFUSED, said("Here is C3."), said("Here is C4."), said("Done.")]
    await send(client, material_id, "Strong.")
    await send(client, material_id, "Strong.")
    await client.post(OFFER.format(material_id), json={"accept": False})

    await send(client, material_id, "Strong.")

    note = note_of(tutor_requests(ai)[-1])
    assert "every concept of this objective is taught" not in note
    assert "the quiz is the next step" in note
    assert 'Suro cannot explain these: "Concept C2".' in note


async def test_an_objective_whose_concepts_are_all_refused_does_not_hold_the_next_one(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [REFUSED, REFUSED, said("Here is C3.")]
    material_id = await in_review(client, ai)

    first = await start_ended(client, material_id)
    shown = first[-1]["teaching"]
    second = await start_ended(client, material_id)

    assert [t["text"] for t in shown["turns"]] == [notice("C1", "C2")]
    assert states(shown) == ["unavailable", "unavailable"]
    assert (shown["next"]["title"], shown["every_objective_done"]) == ("Objective O2", False)
    assert second[-1]["teaching"]["turns"][-1]["text"] == "Here is C3."
    assert second[-1]["teaching"]["state"] == "teaching"
    assert len(await ledger_lines(empty_database, "tutor")) == 3


async def test_a_message_after_every_concept_was_refused_hears_of_no_quiz(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [REFUSED, REFUSED, said("Hello.", asks=False)]
    material_id = await in_review(client, ai)
    await start_ended(client, material_id)

    replied = await send(client, material_id, "Why?")

    assert replied[-1]["type"] == "replied"
    note = note_of(tutor_requests(ai)[-1])
    assert "the quiz is the next step" not in note
    assert "Ask no practice question" in note


async def test_a_reply_that_breaks_after_a_refusal_in_the_teaching_keeps_the_mark(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await ready(client, ai)
    ai.scripts["tutor_move"] = [REFUSED, BROKEN, said("Here is C3.")]

    failed = await send(client, material_id, "Strong.")
    replied = await send(client, material_id, "Strong.")

    assert (failed[-1]["type"], replied[-1]["type"]) == ("failed", "replied")
    assert replied[-1]["teaching"]["turns"][-2]["text"] == notice("C2")
    assert len(await ledger_lines(empty_database, "tutor_move")) == 3


async def test_the_log_of_a_refused_explanation_names_its_concept_and_what_followed(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [REFUSED, said()]
    await ready(client, ai)

    refused, served = await ledger_lines(empty_database, "tutor")
    names = {c.id: c.name for c in await rows(empty_database, Concept)}

    assert (names[refused.concept_id or 0], refused.after_refusal) == (
        "Concept C1",
        "concept_unavailable",
    )
    assert (names[served.concept_id or 0], served.after_refusal) == ("Concept C2", None)


async def test_a_reply_that_breaks_after_a_refusal_never_asks_for_the_refused_concept_again(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [REFUSED, BROKEN, said("Here is C2.")]
    material_id = await in_review(client, ai)

    failed = await start_ended(client, material_id)
    replied = await start_ended(client, material_id)

    assert (failed[-1]["type"], replied[-1]["type"]) == ("failed", "replied")
    shown = replied[-1]["teaching"]
    # The learner still reads which concept Suro could not explain.
    assert [t["text"] for t in shown["turns"]] == [notice("C1"), "Here is C2."]
    assert ai.jobs().count("tutor") == 3


async def test_a_refused_reply_to_a_message_stays_in_place_and_makes_nothing_unavailable(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await ready(client, ai)
    before = await view(client, material_id)
    ai.scripts["tutor_rating"] = rated("weak")
    ai.scripts["tutor_move"] = [Streamed(in_pieces('{"message": "Part'), REFUSED)]

    failed = await send(client, material_id, "Weak.")
    after = await view(client, material_id)

    assert failed[-1]["type"] == "failed"
    assert "cannot reply to this message" in failed[-1]["detail"]
    kept = {"failure": failed[-1]["detail"], "failed_message": "Weak."}
    assert after == before | kept
    [line] = await ledger_lines(empty_database, "tutor_move")
    assert line.after_refusal == "stayed"


async def test_a_step_that_ran_for_long_makes_no_further_call_after_a_refusal(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await in_review(client, ai)
    ai.scripts["tutor"] = [REFUSED]
    send_real = ai.send

    async def slow(*args, **kw):
        clock.time += timedelta(minutes=101)
        return await send_real(*args, **kw)

    ai.send = slow
    failed = events(await client.post(START.format(material_id)))

    # A second call could still run when the step expires, and a second step could start beside it.
    assert failed[-1]["type"] == "failed"
    assert ai.jobs().count("tutor") == 1


async def test_the_learner_can_still_change_the_objectives_after_a_refusal_and_a_failed_start(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai)
    ai.scripts["tutor"] = [REFUSED, BROKEN, said("Here is C2.")]
    await start_ended(client, material_id)

    # The unavailable concept goes.
    changed = await ask_change(client, ai, material_id, change_json(kept("O1", "C2"), O2))
    replied = await start_ended(client, material_id)

    assert changed["change"]["state"] == "changed"
    assert [t["text"] for t in replied[-1]["teaching"]["turns"]] == ["Here is C2."]
    refused, *_ = await ledger_lines(empty_database, "tutor")
    assert (refused.after_refusal, refused.concept_id) == ("concept_unavailable", None)


async def test_after_a_pause_the_handoff_names_what_suro_could_not_explain(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await ready(client, ai)
    ai.scripts["tutor_move"] = [REFUSED, said("Here is C3.")]
    await send(client, material_id, "Strong.")
    clock.time += timedelta(hours=1)

    await send(client, material_id, "Hello.")

    text = handoff(tutor_requests(ai)[-1])
    assert 'You teach the concept "Concept C3" now. You taught these before it: "Concept C1".' in (
        text
    )
    assert 'Suro cannot explain these: "Concept C2".' in text
    # Suro wrote the notice, and not the tutor.
    assert '{"suro_notice": ' in text


async def test_i_know_this_leaves_out_an_unavailable_concept(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai)
    ai.scripts["tutor"] = [REFUSED, BROKEN]
    await start_ended(client, material_id)

    shown = (await know(client, material_id, "O1")).json()

    assert shown["turns"][-1]["text"] == "Question 1 on C2?"


async def test_a_concept_that_is_unavailable_during_the_quiz_says_so(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [REFUSED, said()]

    material_id = await in_quiz(client, ai)
    await answer(client, material_id, "On C2.")
    shown = await view(client, material_id)

    assert concept_of(shown, "C1")["state"] == "unavailable"
    assert concept_of(shown, "C2")["state"] == "not_asked"
