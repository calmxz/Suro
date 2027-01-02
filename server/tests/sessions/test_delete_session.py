"""The learner deletes a session: its records, its files, and what happens when a part fails."""

import asyncio
import contextvars
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy import func, select, update

from suro import app as suro_app
from suro.app import create_app
from suro.assessment.assessment_models import AssessmentAnswer, AssessmentQuestion
from suro.database import Database
from suro.material.material_view import STEP_EXPIRY
from suro.material.reading_questions import ReadingQuestion
from suro.models import (
    Base,
    BuildsOn,
    Concept,
    FileToDelete,
    Learner,
    Objective,
    QuestionVerdict,
    QuizAnswer,
)
from suro.outside import BROKEN_OFF, OutsideServices
from suro.outside.storage import LocalStorage
from suro.sessions import deleting, sessions
from suro.teaching import teaching
from suro.tutor.tutor_reply import Said, TutorReplies
from tests.gap_support import at_try_question
from tests.quiz_support import answer, in_quiz, judged, saved_answers, view
from tests.review_support import CHANGE, change_json, in_review, kept
from tests.support import (
    FixedClock,
    HeldAi,
    ScriptedAi,
    ai_reply,
    app_tasks_ended,
    checks_ended,
    doubts_json,
    give_text,
    ledger_lines,
    open_client,
    refuse,
    until_a_request_waits_for,
)
from tests.teaching_support import MESSAGES, START, ready_material, rows, said, started

SESSION = "/api/materials/{}"
# What stays after the deletion of a session.
KEPT = {"learners", "ledger_lines", "ocr_lines", "files_to_delete"}


async def row_counts(database: Database) -> dict[str, int]:
    async with database.transaction() as db:
        return {
            table.name: await db.scalar(select(func.count()).select_from(table)) or 0
            for table in Base.metadata.sorted_tables
            if table.name not in KEPT
        }


def copies(storage: LocalStorage) -> list[Path]:
    return sorted(storage.folder.iterdir()) if storage.folder.exists() else []


async def test_a_deletion_removes_every_record_and_both_files_and_keeps_the_spending(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    storage: LocalStorage,
    clock: FixedClock,
) -> None:
    ai.scripts["doubt_check"] = [ai_reply(doubts_json((2, "Cells make energy.")))]
    material_id = await at_try_question(client, ai)
    await checks_ended()
    async with empty_database.transaction() as db:
        # The split of the quiz tests has no link between two objectives.
        second = await db.scalar(select(func.max(Objective.id)))
        first = await db.scalar(select(func.min(Concept.id)))
        db.add(BuildsOn(objective_id=second, concept_id=first))
        # Only a scan or a photo brings one.
        db.add(ReadingQuestion(material_id=material_id, page=1, kind="date", read="1341"))
        # The final assessment comes only after every quiz.
        asked = AssessmentQuestion(
            concept_id=first,
            asks="use",
            question="Q",
            short_answer="A",
            mastery_criterion="M",
            created_at=clock.time,
        )
        db.add(asked)
        await db.flush()
        db.add(
            AssessmentAnswer(
                question_id=asked.id,
                answer="A",
                created_at=clock.time,
                judging_started_at=clock.time,
            )
        )
    before = await row_counts(empty_database)
    spent = [(line.job, line.cost, line.learner_id) for line in await ledger_lines(empty_database)]
    # A table with no row here would prove nothing. A new table of a session joins this test, and
    # clear_session.
    assert [name for name, count in before.items() if count == 0] == []

    response = await client.delete(SESSION.format(material_id))

    assert response.status_code == 200
    assert {name: n for name, n in (await row_counts(empty_database)).items() if n} == {}
    assert copies(storage) == []
    assert sorted(ai.deleted) == sorted(f"file_scripted_{n + 1}" for n in range(len(ai.uploads)))
    assert await rows(empty_database, FileToDelete) == []
    lines = await ledger_lines(empty_database)
    assert [(line.job, line.cost, line.learner_id) for line in lines] == spent
    assert (await client.get(SESSION.format(material_id))).status_code == 404


async def test_a_deletion_leaves_the_other_sessions(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, storage: LocalStorage
) -> None:
    stays = await at_try_question(client, ai)
    await checks_ended()
    before = await row_counts(empty_database)
    shown, uploads = await view(client, stays), len(ai.uploads)
    ai.scripts["tutor"] = [said()]
    goes = await ready_material(client, ai)
    await client.post(START.format(goes))
    await checks_ended()

    await client.delete(SESSION.format(goes))

    assert await row_counts(empty_database) == before
    assert await view(client, stays) == shown
    assert (await client.get(SESSION.format(stays))).json()["state"] == "ready"
    assert ai.deleted == [f"file_scripted_{n}" for n in range(uploads + 1, len(ai.uploads) + 1)]
    assert len(copies(storage)) == 1
    lines = await ledger_lines(empty_database)
    assert {line.material_id for line in lines} == {stays, None}


async def test_a_file_that_anthropic_does_not_delete_is_tried_again_at_the_next_deletion(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, storage: LocalStorage
) -> None:
    ai.keeps = {"file_scripted_1"}
    first = await give_text(client, "Cells.")
    second = await give_text(client, "Food.")

    response = await client.delete(SESSION.format(first))

    # The session is gone for the learner, and Suro's own copy too.
    assert response.status_code == 200
    assert (await client.get(SESSION.format(first))).status_code == 404
    assert len(copies(storage)) == 1
    [left] = await rows(empty_database, FileToDelete)
    assert (left.service, left.name) == ("anthropic", "file_scripted_1")

    ai.keeps = set()
    await client.delete(SESSION.format(second))

    assert sorted(ai.deleted) == ["file_scripted_1", "file_scripted_2"]
    assert await rows(empty_database, FileToDelete) == []


async def test_a_copy_that_the_storage_does_not_delete_stays_listed_and_the_other_file_goes(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    storage: LocalStorage,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fails(_: str) -> None:
        raise PermissionError("The file is in use.")

    monkeypatch.setattr(storage, "delete", fails)
    material_id = await give_text(client)

    await client.delete(SESSION.format(material_id))

    [copy] = copies(storage)
    [left] = await rows(empty_database, FileToDelete)
    assert (left.service, left.name) == ("storage", str(copy))
    assert ai.deleted == ["file_scripted_1"]


async def test_a_start_of_the_server_tries_the_left_files_again(
    empty_database: Database, ai: ScriptedAi, clock: FixedClock, storage: LocalStorage
) -> None:
    async with empty_database.transaction() as db:
        db.add(FileToDelete(service="anthropic", name="file_left"))
    app = create_app(
        empty_database,
        OutsideServices(ai=ai, clock=clock, storage=storage),
        web_origin="http://web.test",
        allowed_hosts=["suro.test"],
    )

    async with app.router.lifespan_context(app):
        await app_tasks_ended()

    assert ai.deleted == ["file_left"]
    assert await rows(empty_database, FileToDelete) == []


async def test_records_that_the_database_does_not_delete_leave_the_whole_session(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    storage: LocalStorage,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    material_id = await give_text(client)
    monkeypatch.setattr(deleting, "unlink_spending", refuse)

    response = await client.delete(SESSION.format(material_id))

    assert response.status_code == 503
    assert response.json()["detail"] == "Suro could not delete this session. Try again."
    assert (await client.get(SESSION.format(material_id))).json()["state"] == "ready"
    assert (ai.deleted, len(copies(storage))) == ([], 1)
    assert await rows(empty_database, FileToDelete) == []


@pytest.mark.slow
async def test_a_database_that_does_not_answer_says_that_the_session_is_not_deleted(
    ai: ScriptedAi, clock: FixedClock, storage: LocalStorage
) -> None:
    # Nothing listens on this port.
    closed = Database("postgresql+asyncpg://suro:suro@127.0.0.1:1/suro")
    async with open_client(closed, OutsideServices(ai=ai, clock=clock, storage=storage)) as client:
        response = await client.delete(SESSION.format(1))
    await closed.close()

    assert (response.status_code, response.json()["detail"]) == (503, sessions.NOT_DELETED)


async def test_a_second_deletion_of_a_session_changes_nothing(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await give_text(client)

    first = await client.delete(SESSION.format(material_id))
    second = await client.delete(SESSION.format(material_id))

    assert (first.status_code, second.status_code) == (200, 200)
    assert ai.deleted == ["file_scripted_1"]


async def test_a_deletion_while_suro_replies_is_refused(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi("tutor")
    held.scripts["tutor"] = [said()]
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await ready_material(client, held)
        start = asyncio.create_task(client.post(START.format(material_id)))
        async with asyncio.timeout(5):
            await held.asked.wait()
        refused = await client.delete(SESSION.format(material_id))
        held.release.set()
        await start
        await checks_ended()
        after = await client.delete(SESSION.format(material_id))

    assert (refused.status_code, refused.json()["detail"]) == (409, teaching.BUSY)
    assert after.status_code == 200


@pytest.mark.usefixtures("fast_retries")
async def test_a_deletion_while_the_judge_reads_keeps_its_cost_and_saves_nothing_else(
    empty_database: Database,
    clock: FixedClock,
    storage: LocalStorage,
    caplog: pytest.LogCaptureFixture,
) -> None:
    held = HeldAi("judge")
    held.scripts["judge"] = [judged()]
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await in_quiz(client, held)
        await checks_ended()
        await answer(client, material_id, "Cells make energy.")
        async with asyncio.timeout(5):
            await held.asked.wait()
        caplog.clear()
        response = await client.delete(SESSION.format(material_id))
        held.release.set()

    assert response.status_code == 200
    [line] = await ledger_lines(empty_database, job="judge")
    assert (line.material_id, line.cost > 0) == (None, True)
    assert {name: n for name, n in (await row_counts(empty_database)).items() if n} == {}
    assert caplog.records == []


@pytest.mark.usefixtures("fast_retries")
async def test_a_deletion_while_a_check_reads_keeps_its_cost_and_saves_nothing_else(
    empty_database: Database,
    clock: FixedClock,
    storage: LocalStorage,
    caplog: pytest.LogCaptureFixture,
) -> None:
    held = HeldAi("doubt_check")
    held.scripts["tutor"] = [said()]
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await ready_material(client, held)
        await client.post(START.format(material_id))
        async with asyncio.timeout(5):
            await held.asked.wait()
        response = await client.delete(SESSION.format(material_id))
        held.release.set()

    assert response.status_code == 200
    [line] = await ledger_lines(empty_database, job="doubt_check")
    assert (line.material_id, line.objective_id, line.cost > 0) == (None, None, True)
    assert {name: n for name, n in (await row_counts(empty_database)).items() if n} == {}
    assert [r for r in caplog.records if r.levelname == "ERROR"] == []


async def test_a_verdict_that_is_being_saved_does_not_stop_a_deletion(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi("judge")
    held.scripts["judge"] = [judged()]
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await in_quiz(client, held)
        await answer(client, material_id, "Cells make energy.")
        [saved] = await saved_answers(empty_database)
        # The request is not a part of the transaction below.
        outer = contextvars.copy_context()
        # The save of a verdict, which commits after the deletion has started.
        async with empty_database.transaction() as db:
            await db.get_one(QuizAnswer, saved.id, with_for_update=True)
            db.add(
                QuestionVerdict(
                    quiz_question_id=saved.quiz_question_id, verdict="move_on", answer_id=saved.id
                )
            )
            await db.flush()
            deletion = asyncio.create_task(
                client.delete(SESSION.format(material_id)), context=outer
            )
            await until_a_request_waits_for(db)
        response = await deletion
        held.release.set()

    assert response.status_code == 200
    assert await rows(empty_database, QuestionVerdict) == []


async def test_a_change_of_the_objectives_deletes_the_file_of_a_failed_start(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai)
    ai.scripts["tutor"] = [ConnectionError("The network is down.")]
    await client.post(START.format(material_id))
    await checks_ended()
    ai.scripts["objective_change"] = [ai_reply(change_json(kept("O1", "C1", "C2")))]

    await client.post(CHANGE.format(material_id), json={"text": "Only the first one."})

    # The file of the material stays, and the pages of the failed start go.
    assert ai.deleted == ["file_scripted_2"]
    assert await rows(empty_database, FileToDelete) == []


async def test_a_step_that_was_cut_off_and_expired_does_not_block_a_deletion(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await give_text(client)
    async with empty_database.transaction() as db:
        await db.execute(update(Learner).values(step_started_at=clock.now()))

    held = await client.delete(SESSION.format(material_id))
    clock.time += STEP_EXPIRY
    freed = await client.delete(SESSION.format(material_id))

    assert (held.status_code, freed.status_code) == (409, 200)


async def test_a_deletion_forgets_the_failed_message_of_its_session_only(
    empty_database: Database,
    clock: FixedClock,
    storage: LocalStorage,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    kept_replies: list[TutorReplies] = []

    def noted(*args: Any) -> TutorReplies:
        kept_replies.append(TutorReplies(*args))
        return kept_replies[-1]

    monkeypatch.setattr(suro_app, "TutorReplies", noted)
    outside = OutsideServices(ai=ai, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        ids = []
        for text in ("My first words.", "My other words."):
            ai.scripts["tutor"] = [said()]
            ids.append(await started(client, ai))
            ai.scripts["tutor_rating"] = [ai_reply("", stop_reason=BROKEN_OFF)]
            await client.post(MESSAGES.format(ids[-1]), json={"text": text})
        [replies] = kept_replies
        before = {i: failed.said for i, failed in replies.failed.items()}

        await client.delete(SESSION.format(ids[0]))

    assert before == {ids[0]: Said("My first words."), ids[1]: Said("My other words.")}
    assert list(replies.failed) == [ids[1]]
