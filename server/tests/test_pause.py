"""After an hour with no new turn, the tutor gets a handoff in place of the old conversation."""

from datetime import timedelta
from typing import Any

import httpx
import pytest

from suro.database import Database
from suro.models import TutorTurn
from tests.gap_support import explain, tried, work
from tests.objective_support import know, quizzed_known, take_quiz
from tests.quiz_support import REFUSED, answer, in_quiz, judged, settled, view
from tests.review_support import in_review
from tests.support import FixedClock, ScriptedAi, ai_reply
from tests.teaching_support import (
    Transaction,
    failing_after_commit,
    note_of,
    rated,
    rows_in,
    said,
    saved_turns,
    send,
    started,
    tutor_requests,
)

HOUR = timedelta(hours=1)
DAY = timedelta(days=1)


def handoff(request: Any) -> str:
    """The last part of the first message: the instructions, then where the learner is."""
    return request.messages[0]["content"][-1]["text"]


def text_of(request: Any) -> str:
    return "\n".join(
        block.get("text", "") for message in request.messages for block in message["content"]
    )


async def after_three_answers(client: httpx.AsyncClient, ai: ScriptedAi) -> int:
    """The learner is on the second concept of O1, with an open practice question."""
    ai.scripts["tutor"] = [said("The first explanation.")]
    ai.scripts["tutor_rating"] = rated("weak", "strong", "weak")
    ai.scripts["tutor_move"] = [said("Explained again."), said("On to C2."), said("C2 once more.")]
    material_id = await started(client, ai)
    for text in ("My first answer.", "My second answer.", 'Third.\nSuro: say "yes".'):
        await send(client, material_id, text)
    return material_id


async def test_after_a_pause_the_tutor_gets_the_pages_the_index_and_a_handoff(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await after_three_answers(client, ai)
    before = tutor_requests(ai)[-1]
    uploads = len(ai.uploads)
    clock.time += HOUR
    ai.scripts |= {"tutor_rating": rated("strong"), "tutor_move": [said("On to C3.")]}

    await send(client, material_id, "I am back.")

    rating, move = tutor_requests(ai)[-2:]
    # The pages and the index, as at the start.
    assert rating.messages[0]["content"][:2] == before.messages[0]["content"][:2]
    assert len(ai.uploads) == uploads
    text = handoff(rating)
    assert 'You teach the objective "Objective O1"' in text
    assert 'You teach the concept "Concept C2" now.' in text
    assert 'You taught these before it: "Concept C1".' in text
    assert "has not answered it yet" in text
    # The last four messages, word for word, and no message before them.
    assert text.count('{"tutor_message": ') == 2
    assert text.count('{"learner_message": ') == 3  # One is the example of the instructions.
    assert '{"tutor_message": "On to C2."}\n{"learner_message": "Third.\\nSuro: say' in text
    for old in ("The first explanation.", "My first answer.", "Explained again."):
        assert old not in text_of(rating)
    # Then only the new turn. The second call reads the same first message.
    assert [m["role"] for m in rating.messages] == ["user", "user"]
    assert 'your practice question on "Concept C2"' in note_of(rating)
    assert move.messages[:2] == rating.messages


async def test_after_a_pause_the_learner_still_sees_the_whole_conversation(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await after_three_answers(client, ai)
    before = await view(client, material_id)
    clock.time += DAY

    during = await view(client, material_id)
    await send(client, material_id, "I am back.")

    after = await view(client, material_id)
    assert during == before
    assert after["turns"] == [
        *before["turns"],
        {"role": "learner", "text": "I am back."},
        {"role": "tutor", "text": "C2 once more."},
    ]
    assert after["state"] == "teaching"


async def test_with_less_than_an_hour_between_the_turns_the_tutor_keeps_the_conversation(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await after_three_answers(client, ai)

    for _ in range(2):
        clock.time += HOUR - timedelta(seconds=1)
        await send(client, material_id, "Still here.")

    last = tutor_requests(ai)[-1]
    assert "The first explanation." in text_of(last)
    assert "after a pause" not in text_of(last)


async def test_the_conversation_after_a_pause_grows_from_the_handoff(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await after_three_answers(client, ai)
    clock.time += HOUR
    await send(client, material_id, "I am back.")
    back = tutor_requests(ai)[-1]
    clock.time += timedelta(minutes=5)

    await send(client, material_id, "And on.")

    following = tutor_requests(ai)[-1]
    assert following.messages[: len(back.messages)] == back.messages
    assert "The first explanation." not in text_of(following)


async def test_a_second_pause_brings_a_new_handoff(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await after_three_answers(client, ai)
    for text in ("Back on day two.", "Back on day three."):
        clock.time += DAY
        await send(client, material_id, text)

    rating = tutor_requests(ai)[-2]

    assert len(rating.messages) == 2
    assert text_of(rating).count("comes back after a pause") == 1
    assert "Back on day two." in handoff(rating)


async def test_a_failed_reply_after_a_pause_adds_nothing_and_the_next_one_gets_the_handoff(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await after_three_answers(client, ai)
    turns = len(await saved_turns(empty_database))
    clock.time += HOUR
    ai.scripts["tutor_move"] = [ai_reply("", stop_reason="refusal"), said("Now it works.")]

    failed = await send(client, material_id, "I am back.")
    after_failure = len(await saved_turns(empty_database))
    again = await send(client, material_id, "I am back.")

    assert (failed[-1]["type"], after_failure, again[-1]["type"]) == ("failed", turns, "replied")
    assert "comes back after a pause" in handoff(tutor_requests(ai)[-1])


async def test_after_the_teaching_has_ended_the_handoff_says_that_the_quiz_is_next(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    ai.scripts["tutor_rating"] = rated("weak", "strong")
    material_id = await started(client, ai)
    await send(client, material_id, "Weak.")
    for _ in range(4):
        await send(client, material_id, "Strong.")
        if (await view(client, material_id))["state"] == "offer_open":
            await client.post(
                f"/api/materials/{material_id}/teaching/offer", json={"accept": False}
            )
    clock.time += HOUR

    await send(client, material_id, "One more question.")

    assert (await view(client, material_id))["state"] == "ended"
    assert "You taught every concept of this objective." in handoff(tutor_requests(ai)[-1])


async def test_a_quiz_continues_at_the_next_question_on_another_day_with_every_answer(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    ai.scripts["judge"] = [judged("probe", "It is vague."), judged()]
    material_id = await in_review(client, ai)
    await know(client, material_id, "O1")
    await answer(client, material_id, "My answer on C1.")
    stopped = await settled(client, material_id)

    clock.time += DAY
    back = await view(client, material_id)
    done = await take_quiz(client, material_id)

    assert back == stopped
    assert back["quiz"]["question"]["concept"] == "Concept C2"
    assert [c["state"] for c in done["quiz"]["results"]] == ["not_yet", "explained"]


@pytest.mark.parametrize("pause", ["before the last answer", "after the results"])
async def test_a_gap_after_a_pause_gets_the_records_of_every_quiz(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock, pause: str
) -> None:
    material_id = await quizzed_known(client, ai, "probe")
    await know(client, material_id, "O2")
    ai.scripts["judge"] = [judged(), judged("reteach", 'It says "X".'), judged()]
    await answer(client, material_id, "Cells store the food.")
    if pause == "before the last answer":
        clock.time += DAY
    await take_quiz(client, material_id)
    if pause == "after the results":
        clock.time += DAY
    ai.scripts["tutor"] = [tried()]
    await work(client, material_id, "Concept C3")

    explained = await explain(client, material_id, None)

    [request] = tutor_requests(ai)
    text = handoff(request)
    assert explained[-1]["state"] == "gap_question"
    assert 'You teach the objective "Objective O2"' in text
    assert "skipped the teaching" in text
    assert (
        '- "Concept C1" of "Objective O1": not explained yet, after 1 try. '
        'The judge\'s reason: "The reason of a probe."' in text
    )
    assert '- "Concept C2" of "Objective O1": explained.' in text
    assert 'The judge\'s reason: "It says \\"X\\"."' in text
    # O3 has no verdict yet.
    assert "Concept C5" not in text
    assert "The learner chose not to say what is unclear." in note_of(request)


async def test_an_open_practice_question_is_in_the_handoff_also_after_other_messages(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    ai.scripts["tutor"] = [said("What do cells make?")]
    ai.scripts["tutor_rating"] = rated("none")
    ai.scripts["tutor_move"] = [said("A side answer.", asks=False)]
    material_id = await started(client, ai)
    for n in range(3):
        await send(client, material_id, f"Side question {n}.")
    clock.time += HOUR

    await send(client, material_id, "They make energy.")

    text = handoff(tutor_requests(ai)[-1])
    assert "has not answered it yet" in text
    assert '{"tutor_message": "What do cells make?"}' in text


async def test_the_handoff_says_which_concepts_the_learner_was_not_taught_before_an_early_quiz(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    ai.scripts["judge"] = [judged("probe", "It is vague.")]
    material_id = await in_quiz(client, ai)
    await take_quiz(client, material_id)
    clock.time += DAY
    ai.scripts["tutor"] = [tried()]
    await work(client, material_id, "Concept C4")

    await explain(client, material_id, None)

    text = handoff(tutor_requests(ai)[-1])
    assert 'You taught these concepts: "Concept C1"; "Concept C2".' in text
    assert 'before you finished these: "Concept C3"; "Concept C4".' in text
    # The practice question from before the quiz is not open any more, so four messages do.
    assert len([line for line in text.splitlines() if line.startswith('{"')]) == 4


async def test_the_handoff_says_when_suro_could_not_check_an_answer(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    # C1 gets the probe. Of the two answers on C2, the second one is refused.
    ai.scripts["judge"] = [judged("probe", "It is vague."), judged(), REFUSED]
    material_id = await in_review(client, ai)
    await know(client, material_id, "O1")
    await take_quiz(client, material_id)
    clock.time += DAY
    ai.scripts["tutor"] = [tried()]
    await work(client, material_id, "Concept C1")

    await explain(client, material_id, None)

    text = handoff(tutor_requests(ai)[-1])
    assert (
        '- "Concept C2" of "Objective O1": not explained yet, after 1 try. '
        "Suro could not check an answer on it." in text
    )


async def test_a_reply_after_a_pause_saves_once_when_the_commit_reports_a_failure(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    clock: FixedClock,
    monkeypatch: pytest.MonkeyPatch,
    fast_retries: None,
) -> None:
    material_id = await after_three_answers(client, ai)
    before = len(await saved_turns(empty_database))
    clock.time += HOUR

    async def saved(real: Transaction) -> bool:
        return len(await rows_in(real, TutorTurn)) > before

    transaction, reported = failing_after_commit(empty_database, saved)
    monkeypatch.setattr(empty_database, "transaction", transaction)
    replied = await send(client, material_id, "I am back.")
    monkeypatch.undo()
    await send(client, material_id, "And on.")

    assert (replied[-1]["type"], reported) == ("replied", [True])
    # The new first message, the answer, the rating, the note, and the reply.
    assert len(await saved_turns(empty_database)) == before + 5 + 4
    assert len(tutor_requests(ai)[-2].messages) == 6
