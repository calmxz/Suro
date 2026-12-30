"""A run of the test set of the judge that stops before its report, and continues."""

import asyncio
import json
import signal
from collections import Counter
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from judge_set import __main__ as command
from suro import saving
from suro.judge import judge
from suro.outside import BROKEN_OFF, AiRequest, CancelledWithReply
from tests.judge_set_support import (
    ANSWERS,
    ScriptedJudge,
    add_questions,
    answer_in,
    calls,
    make_set,
    report,
    run,
    verdict,
)
from tests.support import Scripted


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    return make_set(tmp_path)


async def test_a_run_stops_at_its_ceiling_and_continues_with_a_higher_one(folder: Path) -> None:
    ai = ScriptedJudge()
    # Two of the three calls reach it, at $0.005 for each.
    with pytest.raises(SystemExit, match=r"\$0.01.* 1 of 3 calls are left.*continue --ceiling"):
        await run(folder, ai, "run", "--ceiling", "0.01")
    assert len(calls(folder)) == len(ai.requests) == 2
    assert not (folder / "runs" / "2026-01-01-1" / "report.gen.md").exists()

    # The ceiling counts the whole run, so the same one sends nothing.
    for arguments in ([], ["--ceiling", "0.01"]):
        with pytest.raises(SystemExit, match="1 of 3 calls are left"):
            await run(folder, ai, "continue", *arguments)
    assert len(ai.requests) == 2

    await run(folder, ai, "continue", "--ceiling", "0.011")
    assert sorted(ai.answers()) == sorted(set(ai.answers()))
    assert len(calls(folder)) == len(ai.requests) == 3
    assert "3 calls, 0 with no verdict. The run cost $0.0150" in report(folder)
    assert "more than its ceiling of $0.011" in report(folder)


async def test_a_run_goes_over_its_ceiling_only_by_the_calls_in_progress(folder: Path) -> None:
    add_questions(folder, 9)
    ai = ScriptedJudge()
    with pytest.raises(SystemExit, match="calls are left"):
        await run(folder, ai, "run", "--ceiling", "0.05")

    # Ten calls reach the ceiling. Three others were in progress at that moment.
    assert 10 <= len(ai.requests) <= 13
    # Each of them has its line.
    assert len(calls(folder)) == len(ai.requests)


async def test_the_answers_to_one_question_never_run_at_the_same_time(folder: Path) -> None:
    add_questions(folder, 5)
    ai = ScriptedJudge()
    await run(folder, ai, "run", "--ceiling", "1", "--repeats", "2")

    assert len(ai.requests) == 36
    assert all(max(Counter(moment).values()) == 1 for moment in ai.moments)
    # The answers to other questions do, a few at a time.
    assert max(map(len, ai.moments)) == 4


async def test_a_run_that_an_error_stopped_continues_with_the_answers_that_are_left(
    folder: Path,
) -> None:
    ai = ScriptedJudge(flawed=ConnectionError("No\nline."))
    with pytest.raises(
        SystemExit, match=r"\(ConnectionError: No line\.\)\. .* 2 of 3 calls are left"
    ):
        await run(folder, ai, "run", "--ceiling", "1")
    assert [line["kind"] for line in calls(folder)] == ["full"]
    with pytest.raises(SystemExit, match="Use the action continue"):
        await run(folder, ai, "run", "--ceiling", "1")
    assert len(ai.requests) == 2

    ai.by_kind["flawed"] = verdict("move_on")
    await run(folder, ai, "continue")

    counts = Counter(answer for _, answer in ai.answers())
    # The call with the error got no reply, so it goes out again.
    assert [counts[text] for text, _ in ANSWERS.values()] == [1, 2, 1]
    assert [line["kind"] for line in calls(folder)] == ["full", "flawed", "side_error"]
    assert "3 calls, 0 with no verdict" in report(folder)
    assert "| flawed | 1 | 0 | 1 | 0 | **fail** |" in report(folder)


class FirstFails(ScriptedJudge):
    """The first call fails while the three others that went out with it still wait."""

    async def next_reply(self, request: AiRequest) -> Scripted:
        first = not self.requests
        reply = await super().next_reply(request)
        if first:
            return ConnectionError("No line.")
        await asyncio.sleep(0.05)
        return reply


async def test_an_error_does_not_lose_the_other_calls_in_progress(folder: Path) -> None:
    add_questions(folder, 3)
    ai = FirstFails()
    with pytest.raises(SystemExit, match="9 of 12 calls are left"):
        await run(folder, ai, "run", "--ceiling", "1")

    # Four calls went out at the same time, and none after the error.
    assert len(ai.requests) == 4
    assert len(calls(folder)) == 3


async def test_an_error_at_the_ceiling_asks_for_a_higher_ceiling(folder: Path) -> None:
    add_questions(folder, 3)
    with pytest.raises(SystemExit, match=r"No line.*continue --ceiling"):
        await run(folder, FirstFails(), "run", "--ceiling", "0.015")


@pytest.mark.parametrize("second", [["continue"], ["run", "--ceiling", "1"]])
async def test_a_second_command_during_a_run_sends_nothing(folder: Path, second: list[str]) -> None:
    add_questions(folder, 3)
    ai, other = ScriptedJudge(), ScriptedJudge()
    first = asyncio.create_task(run(folder, ai, "run", "--ceiling", "1"))
    await asyncio.sleep(0)
    with pytest.raises(SystemExit, match="Another command works on a run"):
        await run(folder, other, *second)
    await first

    assert (len(ai.requests), len(other.requests)) == (12, 0)
    assert len(calls(folder)) == 12


async def test_a_paid_reply_is_saved_after_a_write_that_failed(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(saving, "RETRY_WAITS", (0, 0))
    failures = [PermissionError("Another program has the file.")] * 2
    write = command.write_lines

    def fail_twice(*arguments: Any) -> None:
        if failures:
            raise failures.pop()
        write(*arguments)

    monkeypatch.setattr(command, "write_lines", fail_twice)
    ai = ScriptedJudge()
    await run(folder, ai, "run", "--ceiling", "1")

    assert len(ai.requests) == len(calls(folder)) == 3


async def test_a_run_that_cannot_save_its_replies_stops(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(saving, "RETRY_WAITS", (0, 0))

    def fail(*_: Any) -> None:
        raise PermissionError("Another program has the file.")

    monkeypatch.setattr(command, "write_lines", fail)
    ai = ScriptedJudge()
    with pytest.raises(SystemExit, match="could not save"):
        await run(folder, ai, "run", "--ceiling", "1")

    assert len(ai.requests) == 1


async def test_the_replies_that_the_owner_stopped_keep_their_cost_and_are_not_sent_again(
    folder: Path,
) -> None:
    class Stopped(ScriptedJudge):
        async def next_reply(self, request: AiRequest) -> Scripted:
            self.requests.append(request)
            if len(self.requests) == 2:
                both_run.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError as error:
                so_far = replace(verdict("move_on"), stop_reason=BROKEN_OFF)
                raise CancelledWithReply(so_far) from error
            raise AssertionError

    both_run = asyncio.Event()
    add_questions(folder, 1)
    stopped = Stopped()
    command_task = asyncio.create_task(run(folder, stopped, "run", "--ceiling", "1"))
    async with asyncio.timeout(5):
        await both_run.wait()
    command_task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await command_task
    ai = ScriptedJudge()
    await run(folder, ai, "continue")

    assert len(ai.requests) == 4
    lines = [line for line in calls(folder) if line["stop_reason"] == BROKEN_OFF]
    assert [(line["verdict"], Decimal(line["cost"])) for line in lines] == [
        (None, Decimal("0.005"))
    ] * 2


class BreaksOff(ScriptedJudge):
    """Each reply has started when its call is cancelled."""

    async def next_reply(self, request: AiRequest) -> Scripted:
        self.requests.append(request)
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError as error:
            raise CancelledWithReply(replace(verdict("move_on"), stop_reason=BROKEN_OFF)) from error
        raise AssertionError


@pytest.mark.parametrize("reply", ["finished", "broken off by a first Ctrl+C"])
def test_ctrl_c_while_a_save_waits_for_its_next_try_does_not_lose_the_paid_reply(
    folder: Path, monkeypatch: pytest.MonkeyPatch, reply: str
) -> None:
    def press_soon() -> None:
        asyncio.get_running_loop().call_later(0.05, signal.raise_signal, signal.SIGINT)

    write = command.write_lines
    failures = [PermissionError("Another program has the file.")]

    def fail_once(*arguments: Any) -> None:
        if failures:
            press_soon()
            raise failures.pop()
        write(*arguments)

    # Only the key ends a wait this long.
    monkeypatch.setattr(saving, "RETRY_WAITS", (30,))
    monkeypatch.setattr(command, "write_lines", fail_once)

    async def start(ai: ScriptedJudge) -> None:
        if reply != "finished":
            press_soon()
        await run(folder, ai, "run", "--ceiling", "1")

    stopped = ScriptedJudge() if reply == "finished" else BreaksOff()
    with pytest.raises(KeyboardInterrupt):
        asyncio.run(start(stopped))
    ai = ScriptedJudge()
    asyncio.run(run(folder, ai, "continue"))

    # Three answers, and each one is paid once.
    sent = [answer_in(request) for request in stopped.requests + ai.requests]
    assert sent == [text for text, _ in ANSWERS.values()]


@pytest.mark.parametrize("change", ["judge", "answer", "correct verdict"])
async def test_a_run_does_not_continue_after_a_change_of_the_judge_or_the_set(
    folder: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    ai = ScriptedJudge()
    with pytest.raises(SystemExit):
        await run(folder, ai, "run", "--ceiling", "0.01")
    file = folder / "questions" / "cells-C1-1.json"
    before = file.read_text(encoding="utf-8")
    with monkeypatch.context() as patch:
        edited = json.loads(before)
        if change == "judge":
            patch.setattr(judge, "EFFORT", "low")
        elif change == "answer":
            edited["answers"][2]["answer"] = "Edited."
        else:
            edited["answers"][2]["correct"] = ["reteach"]
        file.write_text(json.dumps(edited), encoding="utf-8")
        with pytest.raises(SystemExit, match="judge or the set changed since the run 2026-01-01-1"):
            await run(folder, ai, "continue", "--ceiling", "1")
    assert len(ai.requests) == len(calls(folder)) == 2

    file.write_text(before, encoding="utf-8")
    await run(folder, ai, "continue", "--ceiling", "1")
    assert len(calls(folder)) == 3


async def test_a_run_of_another_judge_continues_with_that_judge(folder: Path) -> None:
    ai = ScriptedJudge()
    with pytest.raises(SystemExit):
        await run(folder, ai, "run", "--ceiling", "0.01", "--effort", "low", "--repeats", "2")
    await run(folder, ai, "continue", "--ceiling", "1")

    assert {request.effort for request in ai.requests} == {"low"}
    assert len(calls(folder)) == len(ai.requests) == 6


async def test_there_is_nothing_to_continue_after_a_report(folder: Path) -> None:
    ai = ScriptedJudge()
    await run(folder, ai, "run", "--ceiling", "1")
    with pytest.raises(SystemExit, match="No run waits"):
        await run(folder, ai, "continue")

    assert len(ai.requests) == 3
