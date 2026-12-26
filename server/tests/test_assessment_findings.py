"""Claims about faults of the final assessment. Each test states the correct behavior."""

from datetime import timedelta
from typing import Any

import httpx

from suro.database import Database
from suro.outside import BROKEN_OFF, OutsideServices
from suro.outside.storage import LocalStorage
from tests.assessment_support import (
    ASSESSMENT_READ_AGAIN,
    O1_ASKS,
    O2_ASKS,
    SPLIT,
    ask_start,
    once_read,
    quizzed_all,
    reply_to,
    start,
    take_part,
    writer_requests,
    written,
)
from tests.gap_support import answer_try, explain, later, tried, work
from tests.objective_support import know, take_quiz
from tests.quiz_support import (
    QUIZ_START,
    REFUSED,
    judge_tasks,
    judged,
    settled,
    until,
    view,
)
from tests.refusal_support import again, concept_of
from tests.review_support import in_review
from tests.support import FixedClock, HeldAi, ScriptedAi, ai_reply, ledger_lines, open_client
from tests.teaching_support import (
    events,
    handoff,
    note_of,
    rated,
    said,
    send,
    start_ended,
    tutor_requests,
)

LISTED = "The answers on it that did not show the idea yet:\n"


async def quizzed_with_refused_c1(client: httpx.AsyncClient, ai: ScriptedAi) -> int:
    """Every objective had its quiz. The judge refused the quiz answer on C1, and nothing else."""
    material_id = await quizzed_all(client, ai, REFUSED)
    shown = await view(client, material_id)
    assert concept_of(shown, "C1")["unchecked_answers"] == 1
    assert shown["assessment"]["started"] is False
    return material_id


async def test_try_again_on_a_taught_concept_with_no_quiz_question_asks_a_new_assessment_question(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    ai.scripts["tutor"] = [said()]
    ai.scripts["tutor_rating"] = rated("strong")
    ai.scripts["tutor_move"] = [said("Here is the next one.")]
    ai.scripts["judge"] = [judged()]
    ai.scripts["question_writer"] = [written(O1_ASKS), written(O2_ASKS), written({"C4": ["use"]})]
    material_id = await in_review(client, ai, SPLIT)
    await know(client, material_id, "O1")
    await take_quiz(client, material_id)
    clock.time += timedelta(minutes=1)
    # The tutor explains C3 and C4.
    await start_ended(client, material_id)
    for _ in range(2):
        taught = await send(client, material_id, "Strong.")
    assert taught[-1]["teaching"]["state"] == "ended"
    await client.post(QUIZ_START.format(material_id))
    await take_quiz(client, material_id)
    clock.time += timedelta(minutes=1)
    await take_part(client, ai, material_id)
    clock.time += timedelta(minutes=1)
    asked, shown = await take_part(client, ai, material_id, "move_on", REFUSED, REFUSED)
    assert asked[1:] == ["New use question 1 on C4?", "New use question 2 on C4?"]
    assert concept_of(shown, "C4")["state"] == "unavailable"
    ai.scripts["question_writer"] = [written({"C4": ["use"]}, (3,))]
    before = len(ai.requests)

    replied = await again(client, material_id, "C4")

    assert replied[-1]["type"] == "replied"
    jobs = [request.job for request in ai.requests[before:]]
    assert (jobs, replied[-1]["teaching"]["state"]) == (["question_writer"], "assessment")


async def test_try_again_after_a_refused_writer_asks_the_writer_also_after_a_refused_quiz_answer(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_with_refused_c1(client, ai)
    clock.time += timedelta(minutes=1)
    ai.scripts["question_writer"] = [REFUSED]
    [failed] = events(await ask_start(client, material_id))
    assert failed["type"] == "failed"
    assert concept_of(await view(client, material_id), "C1")["state"] == "unavailable"
    ai.scripts["question_writer"] = [written({"C1": ["use"]})]
    ai.scripts["tutor"] = [tried()]
    before = len(ai.requests)

    replied = await again(client, material_id, "C1")

    assert replied[-1]["type"] == "replied"
    jobs = [request.job for request in ai.requests[before:]]
    assert (jobs, replied[-1]["teaching"]["state"]) == (["question_writer"], "assessment")


async def test_a_reteach_that_comes_after_the_second_refusal_still_makes_a_gap(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    ai = HeldAi("nothing")
    async with open_client(empty_database, OutsideServices(ai, clock, storage)) as client:
        material_id = await quizzed_all(client, ai)
        clock.time += timedelta(minutes=1)
        await start(client, material_id)
        for reply in (judged(), REFUSED):
            ai.scripts["judge"] = [reply]
            await reply_to(client, material_id)
            await once_read(client, material_id)
        # Only the judge of "why" waits.
        ai.job = "judge"
        ai.scripts["judge"] = [judged("reteach", "R.", hint="H.")]
        await reply_to(client, material_id)
        await ai.asked.wait()
        ai.job = "nothing"
        ai.scripts["judge"] = [REFUSED]
        await reply_to(client, material_id)
        await until(lambda: len(judge_tasks()) == 1)
        held = await view(client, material_id)
        ai.release.set()
        shown = await once_read(client, material_id)

    # The results wait for the last verdict.
    assert (held["state"], held["assessment"]["reading"]) == ("assessment", True)
    assert concept_of(shown, "C2")["state"] == "not_yet"


async def refused_twice_beside_a_reteach(
    client: httpx.AsyncClient, ai: HeldAi, clock: FixedClock
) -> tuple[int, dict[str, Any]]:
    """C2 got a reteach on "why", and two refused verdicts on "use"."""
    material_id = await quizzed_all(client, ai)
    clock.time += timedelta(minutes=1)
    await start(client, material_id)
    for reply in (judged(), REFUSED):
        ai.scripts["judge"] = [reply]
        await reply_to(client, material_id)
        shown = await once_read(client, material_id)
    assert shown["turns"][-1]["text"] == "New why question 1 on C2?"
    # The judge still reads the answer to "why" when the second question of "use" shows.
    ai.job = "judge"
    ai.scripts["judge"] = [judged("reteach", "R.", hint="H.")]
    await reply_to(client, material_id)
    await ai.asked.wait()
    shown = await view(client, material_id)
    assert shown["turns"][-1]["text"] == "New use question 2 on C2?"
    ai.job = "nothing"
    ai.release.set()
    await once_read(client, material_id)
    ai.scripts["judge"] = [REFUSED]
    assert (await reply_to(client, material_id)).status_code == 200
    shown = await once_read(client, material_id)
    assert shown["state"] != "assessment"
    return material_id, shown


async def test_a_reteach_keeps_a_procedure_a_gap_when_its_other_question_is_refused_twice(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    ai = HeldAi("nothing")
    async with open_client(empty_database, OutsideServices(ai, clock, storage)) as client:
        _, shown = await refused_twice_beside_a_reteach(client, ai, clock)

    count = shown["assessment"]["concept_count"]
    assert (concept_of(shown, "C2")["state"], count) == ("not_yet", 4)


async def test_try_again_never_pays_for_a_question_that_does_not_show(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    ai = HeldAi("nothing")
    async with open_client(empty_database, OutsideServices(ai, clock, storage)) as client:
        material_id, shown = await refused_twice_beside_a_reteach(client, ai, clock)
        if not concept_of(shown, "C2")["can_try_again"]:
            return
        ai.scripts["question_writer"] = [written({"C2": ["use"]}, (3,))]
        before = len(writer_requests(ai))
        [event] = await again(client, material_id, "C2")
        paid = len(writer_requests(ai)) - before

    assert event["type"] == "replied"
    question = event["teaching"]["assessment"]["question"]
    assert question is not None or paid == 0


async def test_a_late_refused_quiz_verdict_does_not_leave_the_assessment_with_no_way_on(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    ai = HeldAi("nothing")
    async with open_client(empty_database, OutsideServices(ai, clock, storage)) as client:
        material_id = await quizzed_with_refused_c1(client, ai)
        clock.time += timedelta(minutes=1)
        ai.scripts["tutor"] = [tried()]
        assert (await again(client, material_id, "C1"))[-1]["type"] == "replied"
        ai.job = "judge"
        ai.scripts["judge"] = [REFUSED]
        assert (await answer_try(client, material_id, "My answer.")).status_code == 200
        await ai.asked.wait()
        ai.job = "nothing"
        assert (await later(client, material_id)).status_code == 200
        clock.time += timedelta(minutes=1)
        ai.scripts["question_writer"] = [written(O1_ASKS)]
        broken = ai_reply("", stop_reason=BROKEN_OFF)
        asked, shown = await take_part(client, ai, material_id, broken, "move_on", "move_on")
        assert len(asked) == 3
        assert shown["assessment"]["unread"] == 1

        ai.release.set()
        await until(lambda: not judge_tasks())
        shown = await view(client, material_id)
        begun = await ask_start(client, material_id)
        read = await client.post(ASSESSMENT_READ_AGAIN.format(material_id))

    # The final assessment has the last word, so the late refusal does not touch the concept.
    assert concept_of(shown, "C1")["state"] != "unavailable"
    now = shown["assessment"]
    way_on = {
        "ended": shown["state"] != "assessment",
        "question": now["question"] is not None,
        "reading": now["reading"],
        "unread": now["unread"] > 0,
        "needs_question": now["needs_question"],
        "start": begun.status_code == 200,
        "read_again": read.status_code == 200,
    }
    assert any(way_on.values()), f"{way_on}, {begun.status_code}, {read.status_code}"


async def one_try(
    client: httpx.AsyncClient, ai: ScriptedAi, material_id: int, verdict: str, said_: str | None
) -> None:
    """The learner gets the question of a new try on C1, and its answer gets the verdict."""
    ai.scripts["tutor"] = [tried()]
    assert (await explain(client, material_id, said_))[-1]["type"] == "replied"
    ai.scripts["judge"] = [judged(verdict, f"The try reason of a {verdict}.", hint="H.")]
    assert (await answer_try(client, material_id, "My answer.")).status_code == 200
    await settled(client, material_id)


async def test_the_last_note_names_the_answer_of_the_assessment_after_a_move_on_at_the_last_try(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai, "probe")
    clock.time += timedelta(minutes=1)
    await work(client, material_id, "Concept C1")
    await one_try(client, ai, material_id, "probe", None)
    await one_try(client, ai, material_id, "move_on", "All of it.")
    c1 = concept_of(await view(client, material_id), "C1")
    assert (c1["state"], c1["tries"]) == ("explained", 3)
    clock.time += timedelta(minutes=1)
    _, shown = await take_part(client, ai, material_id, "reteach")
    assert concept_of(shown, "C1")["state"] == "not_yet"
    clock.time += timedelta(minutes=1)
    assert (await work(client, material_id, "Concept C1")).json()["state"] == "gap_last"
    ai.scripts["tutor"] = [said("Here it is again.", asks=False)]

    await explain(client, material_id, None)

    note = note_of(tutor_requests(ai)[-1])
    assert LISTED in note
    listed = note.split(LISTED, 1)[1].split("\nTell the learner", 1)[0]
    # The last try got a move on. Only the answer of the final assessment did not show the idea.
    assert ("last try" in note, "The full reason of a reteach." in listed) == (False, True), note


async def explained_gap_of_both(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock, pause: timedelta
) -> None:
    """C1 got a probe in the quiz, a reteach in the final assessment, and a new explanation."""
    material_id = await quizzed_all(client, ai, "probe")
    clock.time += timedelta(minutes=1)
    _, shown = await take_part(client, ai, material_id, "reteach")
    assert concept_of(shown, "C1")["reason"] == "Hint: reteach."
    clock.time += pause
    assert (await work(client, material_id, "Concept C1")).json()["state"] == "gap_unclear"
    ai.scripts["tutor"] = [tried()]
    assert (await explain(client, material_id, None))[-1]["type"] == "replied"


async def test_the_note_of_a_new_try_follows_the_reteach_of_the_final_assessment(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    await explained_gap_of_both(client, ai, clock, timedelta(minutes=1))

    note = note_of(tutor_requests(ai)[-1])
    found = ("The full reason of a reteach." in note, "The answers were on the way." in note)
    assert found == (True, False), note


async def test_the_handoff_holds_the_reason_of_the_final_assessment_also_for_a_gap_of_the_quiz(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    await explained_gap_of_both(client, ai, clock, timedelta(hours=2))

    words = handoff(tutor_requests(ai)[-1])
    [record] = [line for line in words.splitlines() if line.startswith('- "Concept C1"')]
    assert "not explained yet" in record
    assert "The full reason of a reteach." in record


async def test_a_second_refused_verdict_on_a_new_try_after_the_assessment_makes_the_concept_unavailable(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai, "probe")
    clock.time += timedelta(minutes=1)
    _, shown = await take_part(client, ai, material_id, "reteach")
    c1 = concept_of(shown, "C1")
    assert (c1["state"], c1["tries"]) == ("not_yet", 1)
    # Both answers come after the final assessment.
    clock.time += timedelta(minutes=1)
    await work(client, material_id, "Concept C1")
    ai.scripts["tutor"] = [tried()]
    await explain(client, material_id, None)
    ai.scripts["judge"] = [REFUSED]
    await answer_try(client, material_id, "My answer.")
    shown = await settled(client, material_id)
    assert (shown["state"], shown["gap"]["can_try_again"]) == ("gap_question", True)
    ai.scripts["tutor"] = [tried(question="Another question?")]
    assert (await again(client, material_id, "C1"))[-1]["type"] == "replied"

    await answer_try(client, material_id, "My answer.")
    shown = await settled(client, material_id)

    lines = [line for line in await ledger_lines(empty_database, "judge") if line.refused_by]
    assert [line.after_refusal for line in lines] == ["offered_new_question", "concept_unavailable"]
    assert (concept_of(shown, "C1")["state"], shown["state"]) == ("unavailable", "results")


async def test_only_a_second_refusal_after_a_probe_makes_the_concept_unavailable(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_all(client, ai)
    await take_part(client, ai, material_id)
    asked, shown = await take_part(client, ai, material_id, REFUSED, "move_on", "probe")
    assert asked[-1] == "New use question 2 on C3?"
    assert shown["assessment"]["needs_question"] is True
    ai.scripts["question_writer"] = [written({"C3": ["use"]}, (3,))]

    asked, shown = await take_part(client, ai, material_id, REFUSED)

    assert asked == ["New use question 3 on C3?"]
    # The verdict on the question after the first refusal was a probe, so this refusal is the first
    # one on the question after the probe. The panel keeps the state of the quiz until the results.
    found = (concept_of(shown, "C3")["state"], shown["assessment"]["needs_question"])
    assert found == ("explained", True)

    # The second refusal after the probe ends the questions on the concept.
    ai.scripts["question_writer"] = [written({"C3": ["use"]}, (4,))]
    asked, shown = await take_part(client, ai, material_id, REFUSED)
    assert asked == ["New use question 4 on C3?"]
    assert (concept_of(shown, "C3")["state"], shown["state"]) == ("unavailable", "results")
