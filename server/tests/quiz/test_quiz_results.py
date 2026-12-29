import asyncio
from datetime import datetime

import httpx
from sqlalchemy import select

from suro.database import Database
from suro.models import QuestionVerdict, QuizQuestion
from suro.outside import OutsideServices
from suro.outside.storage import LocalStorage
from suro.teaching.panel import PanelConcept
from tests.quiz_support import (
    QUESTIONS,
    REFUSED,
    answer,
    in_quiz,
    judged,
    mastery_records,
    saved_answers,
    settled,
    view,
)
from tests.support import FixedClock, HeldAi, ScriptedAi, open_client

PROBE = "Your answer said that cells make energy. It did not say from what."
RETEACH = "Your answer said that cells eat light. That is not correct, because they use food."
# The verdicts in the order of the questions: C1, C2 twice, C3 twice, C4 twice.
VERDICTS = [
    judged(),
    judged(),
    judged("probe", "The full reason of the probe.", hint=PROBE),
    judged(),
    judged(),
    judged("reteach", "The full reason of the reteach.", hint=RETEACH),
    judged(),
]


def not_asked(concept: dict, name: str, count: int) -> dict:
    expected = PanelConcept(
        id=concept["id"],
        name=name,
        state="not_asked",
        move_ons=0,
        question_count=count,
        reason=None,
        latest_try_right=False,
        open_question=None,
        verdict_date=None,
        unchecked_answers=0,
        tries=0,
        decided=False,
        can_work=False,
        can_try_again=False,
        can_check=False,
    )
    return expected.model_dump(mode="json")


async def test_the_verdicts_show_only_when_the_quiz_is_over(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi()
    held.release.set()
    held.scripts["judge"] = list(VERDICTS)
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await in_quiz(client, held)
        before = []
        # Each answer waits for its verdict, so that the verdicts come in the order of the script.
        for n in range(len(QUESTIONS) - 1):
            await answer(client, material_id, f"My answer {n}.")
            before.append(await settled(client, material_id))
        # Every question has an answer, and Suro still reads the last one.
        held.release.clear()
        held.asked.clear()
        await answer(client, material_id, "My last answer.")
        async with asyncio.timeout(5):
            await held.asked.wait()
        before.append(await view(client, material_id))
        held.release.set()
        over = await settled(client, material_id)

    assert [shown["state"] for shown in before] == ["quiz"] * 6 + ["results"]
    assert (before[-1]["quiz"]["question"], before[-1]["quiz"]["reading"]) == (None, True)
    for shown in before:
        assert shown["quiz"]["results"] == []
        assert shown["objectives"][0]["explained"] == 0
        assert {c["state"] for c in shown["objectives"][0]["concepts"]} == {"not_asked"}
    shown_c1 = before[0]["objectives"][0]["concepts"][0]
    assert shown_c1 == not_asked(shown_c1, "Concept C1", 1)
    first, second, third, fourth = over["quiz"]["results"]
    date = clock.now()
    assert first["state"] == "explained"
    assert datetime.fromisoformat(first["verdict_date"]) == date
    assert (second["state"], second["move_ons"], second["question_count"]) == ("not_yet", 1, 2)
    assert (second["reason"], second["verdict_date"]) == (PROBE, None)
    assert (third["state"], third["move_ons"], third["reason"]) == ("explained", 2, None)
    assert (fourth["state"], fourth["move_ons"], fourth["reason"]) == ("not_yet", 1, RETEACH)
    assert over["state"] == "results"
    objective = over["objectives"][0]
    assert (objective["explained"], objective["concept_count"]) == (2, 4)
    assert objective["concepts"] == over["quiz"]["results"]
    # The other objective had no quiz.
    shown_c5 = over["objectives"][1]["concepts"][0]
    assert shown_c5 == not_asked(shown_c5, "Concept C5", 2)
    assert "score" not in str(over).lower()


async def test_a_concept_with_an_answer_that_suro_could_not_check_says_so_when_the_quiz_is_over(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    cut_off = judged(stop_reason="max_tokens")
    # C1 refused, then C2 with a move on and a cut-off call. Every other answer: a move on.
    ai.scripts["judge"] = [REFUSED, judged(), cut_off, judged()]
    material_id = await in_quiz(client, ai)
    during = []
    for n in range(len(QUESTIONS)):
        await answer(client, material_id, f"My answer {n}.")
        during.append(await settled(client, material_id))

    *before, over = during

    for shown in before:
        assert {c["unchecked_answers"] for c in shown["objectives"][0]["concepts"]} == {0}
    first, second, third, _ = over["quiz"]["results"]
    assert (first["state"], first["unchecked_answers"]) == ("not_asked", 1)
    assert (second["state"], second["move_ons"], second["reason"]) == ("not_yet", 1, None)
    assert second["unchecked_answers"] == 1
    assert (third["state"], third["unchecked_answers"]) == ("explained", 0)
    assert over["objectives"][0]["concepts"] == over["quiz"]["results"]


async def test_every_judged_answer_is_saved_with_its_question_verdict_and_date(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    ai.scripts["judge"] = list(VERDICTS)
    material_id = await in_quiz(client, ai)
    for n in range(len(QUESTIONS)):
        await answer(client, material_id, f"My answer {n}.")
        await settled(client, material_id)

    answers = await saved_answers(empty_database)
    async with empty_database.transaction() as db:
        questions = dict((await db.execute(select(QuizQuestion.id, QuizQuestion.question))).all())
        latest = (
            await db.execute(select(QuestionVerdict.quiz_question_id, QuestionVerdict.verdict))
        ).all()
    records = await mastery_records(empty_database)

    assert [questions[a.quiz_question_id] for a in answers] == QUESTIONS
    assert [a.verdict for a in answers] == [
        "move_on",
        "move_on",
        "probe",
        "move_on",
        "move_on",
        "reteach",
        "move_on",
    ]
    assert {a.judged_at for a in answers} == {clock.now()}
    assert (answers[2].reason, answers[2].hint) == ("The full reason of the probe.", PROBE)
    assert {(a.quiz_question_id, a.verdict) for a in answers} == set(latest)
    assert sorted(records) == [("gap", 1), ("gap", 1), ("mastery", 1), ("mastery", 1)]
