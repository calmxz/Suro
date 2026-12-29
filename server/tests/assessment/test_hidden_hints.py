"""The panel hides the hint on a concept while Suro asks about it: see ADR 0028."""

from typing import Any

import httpx

from suro.database import Database
from suro.outside import OutsideServices
from suro.outside.storage import LocalStorage
from tests.assessment_support import (
    PROBE,
    answer_on,
    ask_check,
    assessed,
    new_try,
    on_c3,
    once_read,
    quizzed_all,
    reply_to,
    start,
)
from tests.gap_support import later, work
from tests.quiz_support import judged, view
from tests.support import FixedClock, HeldAi, ScriptedAi, open_client
from tests.teaching_support import events

OLD = judged("reteach", hint="The old hint.")
# The verdicts of the quizzes that leave a hint on C1, C2, and C3.
QUIZ = (OLD, OLD, "move_on", OLD)


def open_hints(shown: dict[str, Any]) -> dict[str, str | None]:
    """The hint on each concept that is "Not yet"."""
    return {
        c["name"].removeprefix("Concept "): c["reason"]
        for o in shown["objectives"]
        for c in o["concepts"]
        if c["state"] == "not_yet"
    }


async def test_the_hints_on_the_objective_in_work_hide_until_its_questions_are_over(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_all(client, ai, *QUIZ)
    old = "The old hint."
    assert open_hints(await view(client, material_id)) == {"C1": old, "C2": old, "C3": old}

    shown = await start(client, material_id)
    assert open_hints(shown) == {"C1": None, "C2": None, "C3": old}
    ai.scripts["judge"] = [judged("reteach", hint="The newest hint.")]
    await reply_to(client, material_id, shown=shown)
    # The answers decided C1 already, and the questions on C2 are still open.
    shown = await once_read(client, material_id)
    assert open_hints(shown) == {"C1": None, "C2": None, "C3": old}

    _, shown = await answer_on(client, ai, material_id, shown)
    assert open_hints(shown) == {"C1": "The newest hint.", "C3": old}


async def test_a_new_check_hides_the_hint_on_its_concept_only(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai)
    # C1 and C2 are in the same objective.
    await assessed(client, ai, clock, material_id, "reteach", "reteach", o2=("reteach",))
    await work(client, material_id, "Concept C1")
    await new_try(client, ai, material_id, "reteach")
    await new_try(client, ai, material_id, "reteach", "All of it.")
    before = (await later(client, material_id)).json()
    others = {"C2": "Hint: reteach.", "C3": "Hint: reteach."}
    assert open_hints(before) == {"C1": "Try hint: reteach."} | others

    [event] = events(await ask_check(client, material_id, "C1"))
    assert event["teaching"]["assessment"]["check_on"] == "Concept C1"
    assert open_hints(event["teaching"]) == {"C1": None} | others

    newest = judged("reteach", hint="The newest hint.")
    _, shown = await answer_on(client, ai, material_id, event["teaching"], newest)
    assert open_hints(shown) == {"C1": "The newest hint."} | others


async def test_the_hint_stays_hidden_while_suro_reads_the_answer_or_writes_another_question(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    ai = HeldAi("nothing")
    async with open_client(empty_database, OutsideServices(ai, clock, storage)) as client:
        material_id = await on_c3(client, ai, *QUIZ)
        await reply_to(client, material_id)
        await once_read(client, material_id)
        # The answer on C3 is on the way, so it brings one more question.
        ai.scripts["judge"] = [PROBE]
        ai.job = "judge"
        await reply_to(client, material_id)
        await ai.asked.wait()
        reading = await view(client, material_id)

        ai.job = "question_writer"
        ai.asked.clear()
        ai.release.set()
        ai.release.clear()
        await ai.asked.wait()
        writing = await view(client, material_id)
        ai.release.set()
        await once_read(client, material_id)

    assert (reading["assessment"]["reading"], open_hints(reading)) == (True, {"C3": None})
    assert (writing["assessment"]["writing_lost_at"] is None, open_hints(writing)) == (
        False,
        {"C3": None},
    )
