"""The actions that read and prepare the saved data of a paid run."""

from datetime import datetime, timedelta

import httpx
import pytest
from sqlalchemy import DateTime, text

from suro.assessment.assessment_models import AssessmentAnswer, AssessmentQuestion, Base
from suro.database import Database
from suro.gap.gap_models import TryQuestion
from suro.models import MasteryRecord, QuizAnswer, QuizQuestion, TutorConversation, TutorTurn
from tests import paid_run_copy
from tests.assessment_support import (
    ask_check,
    assessed,
    can_check,
    quizzed_all,
    start,
    write_asked,
)
from tests.gap_support import tried
from tests.objective_support import quizzed_known
from tests.quiz_support import taught, view
from tests.refusal_support import again, can_try_again, concept_of
from tests.review_support import in_review
from tests.support import FixedClock, ScriptedAi
from tests.teaching_support import handoff, rated, rows, said, send, started, tutor_requests

MOVED = (
    TutorConversation,
    TutorTurn,
    QuizAnswer,
    TryQuestion,
    AssessmentQuestion,
    AssessmentAnswer,
    MasteryRecord,
)


@pytest.fixture
async def as_copy(empty_database: Database, monkeypatch: pytest.MonkeyPatch) -> None:
    """The test database stands in for the copy."""
    async with empty_database.transaction() as db:
        name = await db.scalar(text("select current_database()"))
    monkeypatch.setattr(paid_run_copy, "COPY_DATABASE", name)


async def times(database: Database) -> dict[tuple[str, str, int], datetime | None]:
    """Every time of the tables of a session, by its table, its column, and its place."""
    found: dict[tuple[str, str, int], datetime | None] = {}
    for model in MOVED:
        saved: list[Base] = sorted(
            await rows(database, model),
            key=lambda row: [getattr(row, key.name) for key in type(row).__table__.primary_key],
        )
        for column in model.__table__.columns:
            if isinstance(column.type, DateTime):
                for place, row in enumerate(saved):
                    found[model.__tablename__, column.name, place] = getattr(row, column.name)
    return found


@pytest.mark.parametrize("action", ["pause", "refuse"])
async def test_an_action_that_writes_refuses_a_database_that_is_not_the_copy(
    client: httpx.AsyncClient, ai: ScriptedAi, empty_database: Database, action: str
) -> None:
    material_id = await quizzed_known(client, ai)
    concept_id = concept_of(await view(client, material_id), "C1")["id"]
    before = await times(empty_database), await view(client, material_id)
    arguments = [str(material_id), "2"] if action == "pause" else [str(concept_id)]

    with pytest.raises(SystemExit, match="changes only suro_dev"):
        await paid_run_copy.run(empty_database, [action, *arguments])

    assert (await times(empty_database), await view(client, material_id)) == before


@pytest.mark.usefixtures("as_copy")
async def test_after_a_pause_the_tutor_gets_a_handoff(
    client: httpx.AsyncClient, ai: ScriptedAi, empty_database: Database
) -> None:
    material_id = await started(client, ai)
    ai.scripts |= {"tutor_rating": rated("weak"), "tutor_move": [said("Once more.")]}

    await paid_run_copy.run(empty_database, ["pause", str(material_id), "2"])
    await send(client, material_id, "I am back.")

    assert 'You teach the objective "Objective O1"' in handoff(tutor_requests(ai)[-1])


@pytest.mark.usefixtures("as_copy")
async def test_after_a_pause_a_finished_final_assessment_is_not_an_open_check(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock, empty_database: Database
) -> None:
    material_id = await quizzed_all(client, ai)
    before = await assessed(client, ai, clock, material_id)
    assert can_check(before)

    await paid_run_copy.run(empty_database, ["pause", str(material_id), "48"])

    after = await view(client, material_id)
    # The results show their dates, which moved.
    for key in ("running", "check_on", "objective", "question", "complete", "explained"):
        assert after["assessment"][key] == before["assessment"][key]
    assert can_check(after) == can_check(before)
    ai.scripts["question_writer"] = [write_asked]
    assert (await ask_check(client, material_id, "C1")).status_code == 200
    assert (await view(client, material_id))["assessment"]["check_on"] == "Concept C1"


@pytest.mark.usefixtures("as_copy")
async def test_a_pause_moves_every_time_of_this_session_and_of_no_other_one(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock, empty_database: Database
) -> None:
    material_id = await quizzed_all(client, ai)
    await assessed(client, ai, clock, material_id)
    before = await times(empty_database)

    await paid_run_copy.run(empty_database, ["pause", str(material_id), "1.5"])

    after = await times(empty_database)
    assert {name for name, *_ in before} >= {"tutor_turns", "assessment_answers", "mastery_records"}
    interval = timedelta(hours=1.5)
    assert after == {key: time and time - interval for key, time in before.items()}

    other = await started(client, ai)
    now = await times(empty_database)
    await paid_run_copy.run(empty_database, ["pause", str(other), "1"])
    changed = {key[0] for key, time in (await times(empty_database)).items() if time != now[key]}
    assert changed == {"tutor_conversations", "tutor_turns"}


@pytest.mark.usefixtures("as_copy")
async def test_a_refused_concept_with_no_answer_can_be_explained_again(
    client: httpx.AsyncClient, ai: ScriptedAi, empty_database: Database
) -> None:
    material_id = await taught(client, ai)
    concept_id = concept_of(await view(client, material_id), "C1")["id"]

    await paid_run_copy.run(empty_database, ["refuse", str(concept_id)])

    shown = await view(client, material_id)
    assert concept_of(shown, "C1")["state"] == "unavailable"
    assert can_try_again(shown) == ["C1"]


@pytest.mark.usefixtures("as_copy")
async def test_a_refused_verdict_brings_a_new_question(
    client: httpx.AsyncClient, ai: ScriptedAi, empty_database: Database
) -> None:
    material_id = await quizzed_known(client, ai, "reteach")
    concept_id = concept_of(await view(client, material_id), "C1")["id"]
    assert can_try_again(await view(client, material_id)) == []

    await paid_run_copy.run(empty_database, ["refuse", str(concept_id)])

    assert can_try_again(await view(client, material_id)) == ["C1"]
    ai.scripts["tutor"] = [tried()]
    await again(client, material_id, "C1")
    assert "Suro could not check the answer" in str(tutor_requests(ai)[-1].messages[-1])


@pytest.mark.usefixtures("as_copy")
async def test_a_concept_with_two_quiz_questions_is_not_changed(
    client: httpx.AsyncClient, ai: ScriptedAi, empty_database: Database
) -> None:
    material_id = await quizzed_known(client, ai)
    before = await view(client, material_id)

    with pytest.raises(SystemExit, match="exactly one quiz question"):
        await paid_run_copy.run(empty_database, ["refuse", str(concept_of(before, "C2")["id"])])

    assert await view(client, material_id) == before


async def test_the_questions_have_their_ids_also_before_suro_asks_them(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    empty_database: Database,
    capsys: pytest.CaptureFixture[str],
) -> None:
    await in_review(client, ai)
    of_other = {q.id for q in await rows(empty_database, QuizQuestion)}
    material_id = await quizzed_all(client, ai)
    await start(client, material_id)

    await paid_run_copy.run(empty_database, ["questions", str(material_id)])

    printed = capsys.readouterr().out.splitlines()
    of_quiz = {q.id for q in await rows(empty_database, QuizQuestion)} - of_other
    written = await rows(empty_database, AssessmentQuestion)
    assert [line.split(" | ")[0] for line in printed] == [
        *(f"quiz {id_}" for id_ in sorted(of_quiz)),
        *(f"assessment {id_}" for id_ in sorted(q.id for q in written)),
    ]
    not_asked = [q for q in written if q.asked_at is None]
    assert not_asked
    for question in not_asked:
        [line] = [line for line in printed if line.startswith(f"assessment {question.id} |")]
        assert repr(question.question) in line


async def test_the_files_name_their_material(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    empty_database: Database,
    capsys: pytest.CaptureFixture[str],
) -> None:
    material_id = await started(client, ai)
    [conversation] = await rows(empty_database, TutorConversation)

    await paid_run_copy.run(empty_database, ["files"])

    printed = capsys.readouterr().out.splitlines()
    assert f"conversation of material {material_id} {conversation.file_id}" in printed
