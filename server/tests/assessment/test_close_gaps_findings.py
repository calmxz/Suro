"""Claims about faults of the last gaps and the new checks. Each test states the correct behavior."""

from datetime import timedelta
from typing import Any

import httpx
import pytest

from suro.database import Database
from suro.outside import BROKEN_OFF
from tests.assessment_support import (
    O2_ASKS,
    ask_check,
    assessed,
    can_check,
    new_try,
    quizzed_all,
    take_part,
    write_asked,
    writer_requests,
    written,
)
from tests.gap_support import explain, later, tried, work
from tests.quiz_support import (
    READ_AGAIN,
    REFUSED,
    fail_record_verdict_once,
    judge_requests,
    judged,
    report_failure_after_verdict_commit,
    saved_answers,
    settled,
    view,
)
from tests.refusal_support import concept_of
from tests.support import (
    FixedClock,
    ScriptedAi,
    ai_reply,
)
from tests.teaching_support import note_of, said, tutor_requests

BROKEN = ai_reply("", stop_reason=BROKEN_OFF)


async def test_a_procedure_with_no_usable_why_question_still_shows_its_gap(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai)
    ai.scripts["question_writer"] = [written({"C1": ["use"], "C2": ["use"]}), written(O2_ASKS)]
    clock.time += timedelta(minutes=1)

    asked, shown = await take_part(client, ai, material_id, "move_on", "reteach")

    assert asked[-1] == "New use question 1 on C2?"
    c2 = concept_of(shown, "C2")
    assert (c2["state"], c2["reason"]) == ("not_yet", "Hint: reteach.")

    # After a right new try, no text can show for the question that Suro never asked.
    clock.time += timedelta(minutes=1)
    await take_part(client, ai, material_id)
    await work(client, material_id, "Concept C2")
    c2 = concept_of(await new_try(client, ai, material_id, "move_on"), "C2")
    assert (c2["latest_try_right"], c2["open_question"], c2["reason"]) == (True, None, None)


async def broken_third_try(client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock) -> int:
    """C1 is a gap of the final assessment. The judge call of try 3 broke, and the learner left."""
    material_id = await quizzed_all(client, ai)
    await assessed(client, ai, clock, material_id, "reteach")
    await work(client, material_id, "Concept C1")
    await new_try(client, ai, material_id, "reteach")
    await new_try(client, ai, material_id, BROKEN, "All of it.")
    clock.time += timedelta(minutes=1)
    shown = (await later(client, material_id)).json()
    assert (shown["quiz"]["unread"], concept_of(shown, "C1")["tries"]) == (1, 2)
    return material_id


async def test_no_check_is_offered_while_the_answer_of_a_new_try_can_be_read_again(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await broken_third_try(client, ai, clock)

    # Its late verdict would use up the tries that the check gives.
    assert can_check(await view(client, material_id)) == []
    assert (await ask_check(client, material_id, "C1")).status_code == 409


async def test_the_note_of_the_full_explanation_names_the_last_try_after_two_new_tries(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai)
    await assessed(client, ai, clock, material_id, "reteach")
    await work(client, material_id, "Concept C1")
    await new_try(client, ai, material_id, "reteach")
    shown = await new_try(client, ai, material_id, "reteach", "All of it.")
    assert shown["state"] == "gap_last"
    ai.scripts["tutor"] = [said("Here it is again.", asks=False)]
    await explain(client, material_id, None)

    first = note_of(tutor_requests(ai)[-1]).splitlines()[0]
    assert ("last try" in first, "answer in the final assessment" in first) == (True, False), first


async def test_the_note_after_a_move_on_at_the_last_try_does_not_say_that_the_try_failed(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai)
    await assessed(client, ai, clock, material_id, "move_on", "reteach", "reteach")
    await work(client, material_id, "Concept C2")
    await new_try(client, ai, material_id, "reteach")
    shown = await new_try(
        client, ai, material_id, "move_on", "All of it.", for_one_in=empty_database
    )
    c2 = concept_of(shown, "C2")
    assert (c2["state"], c2["move_ons"], c2["tries"]) == ("not_yet", 1, 3)
    assert (await work(client, material_id, "Concept C2")).json()["state"] == "gap_last"
    ai.scripts["tutor"] = [said("Here it is again.", asks=False)]
    await explain(client, material_id, None)

    note = note_of(tutor_requests(ai)[-1])
    assert "did not show the idea yet, so" not in note
    # It names the part that is still open, and not the one that the learner just closed.
    assert "New why question 1 on C2?" in note
    assert "New use question 1 on C2?" not in note


async def test_the_note_of_a_new_try_names_both_missing_parts_of_a_procedure(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai)
    await assessed(client, ai, clock, material_id, "move_on", "reteach", "reteach")
    await work(client, material_id, "Concept C2")
    ai.scripts["tutor"] = [tried()]
    await explain(client, material_id, None)

    note = note_of(tutor_requests(ai)[-1])
    assert [note.count(f"New {asks} question 1 on C2?") for asks in ("use", "why")] == [1, 1], note
    assert "ask for each missing part" in note


async def test_a_quiz_answer_is_not_read_again_after_the_final_assessment_decided_its_concept(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai, BROKEN)
    shown = await assessed(client, ai, clock, material_id)
    before = len(judge_requests(ai))
    ai.scripts["judge"] = [judged("reteach", "R.", hint="H.")]

    await client.post(READ_AGAIN.format(material_id))
    after = await settled(client, material_id)

    # The verdict of the paid call changes nothing.
    assert after["objectives"] == shown["objectives"]
    assert (shown["quiz"]["unread"], len(judge_requests(ai)) - before) == (0, 0)


async def test_a_refused_new_try_on_one_concept_does_not_count_for_another_one(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai)
    await assessed(client, ai, clock, material_id, "reteach", "reteach")
    for name in ("C1", "C2"):
        await work(client, material_id, f"Concept {name}")
        shown = await new_try(client, ai, material_id, REFUSED)
        # It is the first refusal on this concept, so the learner can get a new question.
        assert (concept_of(shown, name)["state"], shown["state"]) == ("not_yet", "gap_question")
        assert (await later(client, material_id)).status_code == 200


async def test_a_repeated_request_for_a_check_gets_the_first_one_and_is_paid_once(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai)
    await assessed(client, ai, clock, material_id)
    ai.scripts["question_writer"] = [write_asked]
    before = len(writer_requests(ai))
    header = {"Message-ID": "6f3c1f5e-6a8b-4a55-9a55-0a4f3f2f1c12"}

    replies = [await ask_check(client, material_id, "C1", headers=header) for _ in range(2)]

    assert [reply.status_code for reply in replies] == [200, 200]
    assert len(writer_requests(ai)) == before + 1


@pytest.mark.usefixtures("fast_retries")
@pytest.mark.parametrize("after_commit", [False, True], ids=["refused", "reported after commit"])
async def test_a_verdict_on_a_new_try_whose_save_fails_once_counts_once(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    clock: FixedClock,
    monkeypatch: pytest.MonkeyPatch,
    after_commit: bool,
) -> None:
    material_id = await quizzed_all(client, ai)
    await assessed(client, ai, clock, material_id, "reteach")
    await work(client, material_id, "Concept C1")
    before = len(judge_requests(ai))
    recorded: list[Any] = []
    if after_commit:
        recorded = report_failure_after_verdict_commit(
            monkeypatch, empty_database, "record_new_try"
        )
    else:
        fail_record_verdict_once(monkeypatch, "record_new_try")

    shown = await new_try(client, ai, material_id, "reteach")

    # One record of the verdict, and then the failure.
    assert [call == "reported" for call in recorded] == ([False, True] if after_commit else [])
    answer = (await saved_answers(empty_database))[-1]
    assert (answer.try_number, answer.verdict, answer.failure) == (2, "reteach", None)
    found = concept_of(shown, "C1")["tries"], shown["state"], shown["gap"]["try_number"]
    assert found == (2, "gap_unclear", 3)
    assert len(judge_requests(ai)) == before + 1
