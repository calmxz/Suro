"""A quiz answer that Suro still reads when the final assessment decided its concept: see ADR 0029."""

from datetime import timedelta

from suro.database import Database
from suro.outside import BROKEN_OFF, OutsideServices
from suro.outside.storage import LocalStorage
from tests.assessment_support import assessed, quizzed_all, take_part, written
from tests.gap_support import work
from tests.objective_support import know, take_quiz
from tests.quiz_support import QUIZ_START, READ_AGAIN, answer, judged
from tests.refusal_support import again, concept_of, quizzed_but_c1
from tests.support import FixedClock, HeldAi, ai_reply, open_client
from tests.teaching_support import said, send

BROKEN = ai_reply("", stop_reason=BROKEN_OFF)


async def test_the_learner_can_work_on_a_gap_while_suro_reads_an_old_quiz_answer_on_it(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    ai = HeldAi("nothing")
    async with open_client(empty_database, OutsideServices(ai, clock, storage)) as client:
        material_id = await quizzed_all(client, ai, BROKEN)
        ai.job = "judge"
        await client.post(READ_AGAIN.format(material_id))
        await ai.asked.wait()
        ai.job = "nothing"
        shown = await assessed(client, ai, clock, material_id, "reteach")
        worked = await work(client, material_id, "Concept C1")
        ai.release.set()

    c1 = concept_of(shown, "C1")
    assert c1["state"] == "not_yet"
    assert (c1["can_work"], worked.status_code) == (True, 200), worked.text


async def test_the_result_of_the_final_assessment_shows_while_suro_reads_an_old_quiz_answer(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    ai = HeldAi("nothing")
    async with open_client(empty_database, OutsideServices(ai, clock, storage)) as client:
        material_id = await quizzed_but_c1(client, ai)
        ai.scripts["judge"] = [judged()]
        for title in ("O2", "O3"):
            assert (await know(client, material_id, title)).status_code == 200
            await take_quiz(client, material_id)
        ai.scripts["tutor"] = [said("Here is C1.")]
        assert (await again(client, material_id, "C1"))[-1]["type"] == "replied"
        await send(client, material_id, "Strong.")
        await client.post(QUIZ_START.format(material_id))
        ai.job = "judge"
        assert (await answer(client, material_id, "My answer.")).status_code == 200
        await ai.asked.wait()
        ai.job = "nothing"
        ai.scripts["question_writer"] = [
            written({a: ["use"], b: ["use"]}) for a, b in (("C1", "C2"), ("C3", "C4"), ("C5", "C6"))
        ]
        for _ in range(3):
            clock.time += timedelta(minutes=1)
            _, shown = await take_part(client, ai, material_id)
        ai.release.set()

    assert shown["assessment"]["complete"] is True
    assert concept_of(shown, "C1")["state"] == "explained"
