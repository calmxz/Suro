"""The turn of an answer says that it answers a question that Suro showed."""

import asyncio

import httpx
import pytest
from alembic import command
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from suro.database import Database
from tests.gap_support import answer_try, at_try_question
from tests.support import ScriptedAi, alembic_config, app_tasks_ended, prepare_test_database
from tests.teaching_support import saved_turns

BEFORE_THE_MARK = "1de8bb98bcf6"


async def test_the_turn_of_a_quiz_answer_is_marked_and_the_answer_to_a_new_try_is_a_message(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await at_try_question(client, ai)
    await answer_try(client, material_id, "The answer to the try.")
    await app_tasks_ended()

    marks = {turn.shown: turn.shown_as for turn in await saved_turns(empty_database)}

    assert marks["My answer 0."] == marks["My answer 6."] == "quiz_answer"
    assert marks["The answer to the try."] is None
    assert marks["Strong."] is None


@pytest.mark.database
async def test_the_migration_marks_only_the_saved_answers_to_quiz_questions() -> None:
    url = await prepare_test_database("suro_marks_test")
    config = alembic_config(url)
    await asyncio.to_thread(command.downgrade, config, BEFORE_THE_MARK)
    engine = create_async_engine(url)
    turn = "INSERT INTO tutor_turns (conversation_id, position, role, content, shown, created_at)"
    answer = (
        "INSERT INTO quiz_answers (conversation_id, quiz_question_id, try_number, answer, "
        "created_at, judging_started_at, try_question_id)"
    )
    async with engine.begin() as db:
        for statement in (
            (
                "INSERT INTO materials (id, learner_id, kind, page_count, status, created_at, "
                "step_started_at, session_name, conflicts, broken_rules) SELECT 1, min(id), 'text', 1, "
                "'ready', now(), now(), 'Cells', '{}', '{}' FROM learners"
            ),
            (
                "INSERT INTO objectives (id, material_id, position, title, from_material) "
                "VALUES (1, 1, 0, 'O1', false)"
            ),
            (
                "INSERT INTO concepts (id, objective_id, position, name, kind, pages, quote) "
                "VALUES (1, 1, 0, 'C1', 'idea', '{1}', '')"
            ),
            (
                "INSERT INTO quiz_questions (id, concept_id, position, type, question, short_answer, "
                "mastery_criterion) VALUES (1, 1, 0, 'explain', 'Q', 'A', 'M')"
            ),
            (
                "INSERT INTO tutor_conversations (id, material_id, objective_id, created_at, file_id, "
                "advisor, model, effort, system, tools, reply_format, concept_position, strong_in_row, "
                "practice_open, offered_quiz, state) VALUES (1, 1, 1, now(), 'f', false, 'm', 'low', "
                "'', '[]', '{}', 0, 0, false, false, 'quiz')"
            ),
            (
                "INSERT INTO try_questions (id, conversation_id, concept_id, quiz_question_id, "
                "try_number, question, short_answer, mastery_criterion, created_at) "
                "VALUES (1, 1, 1, 1, 2, 'Q', 'A', 'M', now())"
            ),
            f"{turn} VALUES (1, 0, 'user', '[]', 'Same words.', '2026-01-01T00:00Z')",
            f"{turn} VALUES (1, 1, 'user', '[]', 'Same words.', '2026-01-01T00:01Z')",
            f"{turn} VALUES (1, 2, 'user', '[]', 'A try.', '2026-01-01T00:02Z')",
            f"{answer} VALUES (1, 1, 1, 'Same words.', '2026-01-01T00:01Z', now(), NULL)",
            f"{answer} VALUES (1, 1, 2, 'A try.', '2026-01-01T00:02Z', now(), 1)",
        ):
            await db.execute(text(statement))
    try:
        await asyncio.to_thread(command.upgrade, config, "head")
        async with engine.connect() as db:
            query = text("SELECT shown_as FROM tutor_turns ORDER BY position")
            upgraded = (await db.scalars(query)).all()
        await asyncio.to_thread(command.downgrade, config, BEFORE_THE_MARK)
        async with engine.connect() as db:
            downgraded = (await db.scalars(query)).all()
    finally:
        await engine.dispose()

    assert upgraded == [None, "quiz_answer", None]
    assert downgraded == [None, None, None]
