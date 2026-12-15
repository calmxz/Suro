import asyncio
import os

import pytest
from alembic import command

from suro.database import Database
from suro.outside import ScriptedAi
from tests.support import alembic_config, prepare_test_database


async def test_the_scripted_ai_refuses_a_call_inside_a_transaction(
    empty_database: Database, ai: ScriptedAi
) -> None:
    async with empty_database.transaction():
        with pytest.raises(RuntimeError, match="ADR 0010"):
            await ai.reply("Greet the learner.")

    assert await ai.reply("Greet the learner.")


async def test_the_migrations_build_what_the_models_describe() -> None:
    url = await prepare_test_database("suro_migrations_test")
    await asyncio.to_thread(command.check, alembic_config(url))


def test_no_test_can_reach_an_api_key() -> None:
    assert [name for name in os.environ if name.endswith("_API_KEY")] == []
