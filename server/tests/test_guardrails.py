import ast
import asyncio
import os
from collections.abc import Awaitable, Callable, Iterator
from pathlib import Path
from typing import get_args

import pytest
from alembic import command

from suro.database import Database
from suro.gap.gap_rules import QUIZ_STATES
from suro.models import ConversationState
from suro.outside.anthropic import AnthropicAi
from suro.outside.storage import CloudStorage, LocalStorage
from suro.teaching.teaching import MESSAGE_STATES, NO_MESSAGE_NOW
from tests.support import ScriptedAi, alembic_config, prepare_test_database, split_request

BOUNDARY_CALLS: dict[str, Callable[[Path], Awaitable[object]]] = {
    "scripted AI send": lambda _: ScriptedAi().send(split_request()),
    "scripted AI streamed send": lambda _: ScriptedAi().send(split_request(), print),
    "scripted AI upload": lambda _: ScriptedAi().upload("a.txt", b"a", "text/plain"),
    "real AI send": lambda _: AnthropicAi().send(split_request()),
    "real AI streamed send": lambda _: AnthropicAi().send(split_request(), print),
    "real AI upload": lambda _: AnthropicAi().upload("a.txt", b"a", "text/plain"),
    "scripted AI delete": lambda _: ScriptedAi().delete_file("file_1"),
    "real AI delete": lambda _: AnthropicAi().delete_file("file_1"),
    "storage save": lambda folder: LocalStorage(folder).save("a.txt", b"a"),
    "storage load": lambda folder: LocalStorage(folder).load(str(folder / "a.txt")),
    "storage delete": lambda folder: LocalStorage(folder).delete(str(folder / "a.txt")),
    "cloud storage save": lambda _: CloudStorage("bucket").save("a.txt", b"a"),
    "cloud storage load": lambda _: CloudStorage("bucket").load("a.txt"),
    "cloud storage delete": lambda _: CloudStorage("bucket").delete("a.txt"),
}


@pytest.mark.parametrize("call", BOUNDARY_CALLS.values(), ids=BOUNDARY_CALLS.keys())
async def test_each_outside_call_is_refused_inside_a_transaction(
    empty_database: Database, tmp_path: Path, call: Callable[[Path], Awaitable[object]]
) -> None:
    async with empty_database.transaction():
        with pytest.raises(RuntimeError, match="ADR 0010"):
            await call(tmp_path)


async def test_the_real_ai_with_no_key_says_that_the_key_is_not_set() -> None:
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY is not set"):
        await AnthropicAi().send(split_request())


@pytest.mark.database
async def test_the_migrations_build_what_the_models_describe() -> None:
    url = await prepare_test_database("suro_migrations_test")
    await asyncio.to_thread(command.check, alembic_config(url))


def test_each_state_of_a_conversation_takes_a_message_or_has_the_words_that_refuse_it() -> None:
    assert sorted([*MESSAGE_STATES, *NO_MESSAGE_NOW]) == sorted(get_args(ConversationState))


def test_each_state_that_refuses_a_message_after_the_start_is_one_of_a_quiz_or_of_the_final_assessment() -> (
    None
):
    assert set(NO_MESSAGE_NOW) - {"not_started"} == {*QUIZ_STATES, "assessment"}


def test_no_test_can_reach_an_api_key() -> None:
    assert [name for name in os.environ if name.endswith("_API_KEY")] == []


def returns_of(node: ast.AST) -> Iterator[ast.Return]:
    """The returns of a function itself, and not of a function inside it."""
    for child in ast.iter_child_nodes(node):
        if isinstance(child, ast.Return):
            yield child
        elif not isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            yield from returns_of(child)


def test_no_test_returns_before_its_end() -> None:
    """A test that returns early passes without its assertions. Assert the state instead."""
    found = [
        f"{file.name}:{line.lineno} {test.name}"
        for file in sorted(Path(__file__).parent.glob("**/test_*.py"))
        for test in ast.walk(ast.parse(file.read_text(encoding="utf-8")))
        if isinstance(test, ast.FunctionDef | ast.AsyncFunctionDef)
        and test.name.startswith("test_")
        for line in returns_of(test)
    ]
    assert found == []
