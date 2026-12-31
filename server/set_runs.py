"""A paid run of a test set: its ceiling, its ledger, its lock, and how it continues after a stop.

The test set of the judge and the one of the tutor use it: see ADR 0027 and ADR 0036.
"""

import argparse
import asyncio
import hashlib
import json
import logging
import sqlite3
import sys
from collections import defaultdict
from collections.abc import Callable, Generator, Iterable, Sequence
from contextlib import closing, contextmanager
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from suro import ledger
from suro.outside import Ai, AiReply, AiRequest, CancelledWithReply, Clock
from suro.outside.anthropic import message_params, turned_down
from suro.saving import Lost, save
from suro.sessions.session_name import one_line

log = logging.getLogger(__name__)

# The files of a run: how it started, and its ledger.
START = "run.json"
CALLS = "calls.gen.jsonl"
# In the folder of all runs.
LOCK = "running.lock"
# The calls in progress at the same time. A run can go over its ceiling by their cost.
AT_ONCE = 4
# The stop reason of a call that Anthropic turned down, so it has no reply and no cost.
TURNED_DOWN = "suro:turned_down"

type Call = dict[str, Any]


@dataclass(frozen=True)
class PaidSet:
    """A test set, as a paid run needs it."""

    # The package of its command, and what it tests, in one word.
    name: str
    tested: str
    # The folder of all runs, and the file that a run gets when all its calls are done.
    runs: Path
    end: str
    # The field of a line that is the same for the calls that must go one after the other, so that
    # they find what the first one stored.
    together: str
    # From the options of a run: what the line of each call says before the reply, and its request.
    calls_of: Callable[[dict[str, Any]], tuple[list[Call], dict[str, AiRequest]]]
    # What a reply adds to its line, next to what `used` adds.
    result_of: Callable[[AiReply], Call]
    # Writes the last file of a run, from its folder, its calls in order, and its options.
    finish: Callable[[Path, list[Call], dict[str, Any]], None]

    def open_run(self) -> Path | None:
        """A run that started, and is not done."""
        started = (path.parent for path in self.runs.glob(f"*/{START}"))
        return next((run for run in started if not self.finished(run)), None)

    def finished(self, run: Path) -> bool:
        return (run / self.end).exists()

    def done(self) -> list[Path]:
        """The runs that are done, by day, and then by number: run 10 of a day comes after run 9."""
        return sorted(
            filter(self.finished, self.runs.glob("*")),
            key=run_order,
        )


def run_order(run: Path) -> tuple[str, int, str]:
    return run.name[:10], len(run.name), run.name


@contextmanager
def only_command(runs: Path) -> Generator[None]:
    """Two commands on one run would pay for the same calls twice.

    SQLite locks the file on each system, and the lock ends with the process, also in a crash.
    """
    runs.mkdir(exist_ok=True)
    with closing(sqlite3.connect(runs / LOCK, timeout=0, isolation_level=None)) as lock:
        try:
            lock.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError:
            sys.exit("Another command works on a run now. Wait until it ends. Nothing was sent.")
        yield


def new_run(runs: Path, clock: Clock) -> Path:
    day = clock.now().date().isoformat()
    number = 1
    while (runs / f"{day}-{number}").exists():
        number += 1
    return runs / f"{day}-{number}"


async def start(
    paid_set: PaidSet,
    ai: Ai,
    clock: Clock,
    asked: dict[str, Any],
    ceiling: Decimal,
    paid_already: Callable[[list[Call]], list[Call]] = lambda _: [],
) -> None:
    """Starts a run with these options. The lines that are paid already do not go out again."""
    if waiting := paid_set.open_run():
        sys.exit(
            f"The run {waiting.name} has no {paid_set.end} yet. Use the action continue first."
        )
    lines, requests = paid_set.calls_of(asked)
    paid = paid_already(lines)
    run = new_run(paid_set.runs, clock)
    run.mkdir(parents=True)
    if paid:
        write_lines(run / CALLS, paid)
    started = asked | {"ceiling": str(ceiling), "fingerprint": fingerprint(lines, requests)}
    write_json(run / START, started)
    await send_and_finish(paid_set, ai, run, lines, requests, started)


async def go_on(
    paid_set: PaidSet, ai: Ai, ceiling: Decimal | None, *, keep_turned_down: bool
) -> None:
    """Sends what is left of the run that stopped."""
    if not (run := paid_set.open_run()):
        sys.exit("No run waits to continue.")
    started = read_json(run / START)
    lines, requests = paid_set.calls_of(started)
    if fingerprint(lines, requests) != started["fingerprint"]:
        sys.exit(
            f"The {paid_set.tested} or the set changed since the run {run.name} started, and one "
            "run cannot mix the two. Nothing was sent. Undo the change to continue the run. To "
            f"give the run up and keep its paid replies, delete only the file {run / START}."
        )
    if ceiling:
        started |= {"ceiling": str(ceiling)}
        write_json(run / START, started)
    await send_and_finish(paid_set, ai, run, lines, requests, started, keep_turned_down)


def fingerprint(lines: list[Call], requests: dict[str, AiRequest]) -> str:
    """It changes with each change to what the run sends, or to how a reply counts."""
    sends = [lines, [message_params(request) for request in requests.values()]]
    return hashlib.sha256(json.dumps(sends).encode()).hexdigest()


async def send_and_finish(
    paid_set: PaidSet,
    ai: Ai,
    run: Path,
    lines: list[Call],
    requests: dict[str, AiRequest],
    started: dict[str, Any],
    keep_turned_down: bool = False,
) -> None:
    """Sends each call with no saved line. When all have one, the run is done."""
    ceiling = Decimal(started["ceiling"])
    error = await send_rest(paid_set, ai, run, lines, requests, ceiling, keep_turned_down)
    saved = {call["id"]: call for call in read_lines(run / CALLS)}
    left = len(lines) - len(saved)
    if left:
        spent = spent_on(saved.values())
        why = (
            f"The run {run.name} stopped after an error "
            f"({type(error).__name__}: {one_line(str(error))})."
            if error
            else f"The run {run.name} reached its ceiling of ${ceiling}."
        )
        higher = "" if spent < ceiling else " --ceiling <a higher ceiling, for the whole run>"
        only_these = (
            f" If only these requests are at fault, and not the {paid_set.tested} or the account, "
            "end the run without their replies: continue --keep-turned-down"
            if error and turned_down(error)
            else ""
        )
        sys.exit(
            f"{why} It cost ${spent:.4f} so far, and {left} of {len(lines)} calls are left. To "
            f"continue it: uv run --env-file ../.env python -m {paid_set.name} "
            f"continue{higher}{only_these}"
        )
    # The calls ended in any order, and the last file has them in the order of the set.
    paid_set.finish(run, [saved[line["id"]] for line in lines], started)


async def send_rest(
    paid_set: PaidSet,
    ai: Ai,
    run: Path,
    lines: list[Call],
    requests: dict[str, AiRequest],
    ceiling: Decimal,
    keep_turned_down: bool,
) -> Exception | None:
    """Sends the calls until none is left, the ceiling is reached, or one fails.

    It returns the first error. The calls in progress always end, and each reply is saved.
    """
    saved = read_lines(run / CALLS)
    done = {call["id"] for call in saved}
    failed = False
    groups: dict[str, list[Call]] = defaultdict(list)
    for line in lines:
        if line["id"] not in done:
            groups[line[paid_set.together]].append(line)
    waiting = list(groups.values())

    def result_of(reply: AiReply) -> Call:
        return paid_set.result_of(reply) | used(reply)

    async def write() -> None:
        write_lines(run / CALLS, saved)

    async def result(line: Call) -> Call:
        try:
            return result_of(await ai.send(requests[line["id"]]))
        except Exception as error:
            # With no reply to any of the last calls, the fault can be in all of them.
            # The replies of an earlier run say nothing about this one.
            mine = [call for call in saved if "paid_in" not in call]
            replied = any(call["stop_reason"] != TURNED_DOWN for call in mine[-AT_ONCE:])
            if not (turned_down(error) and (replied or keep_turned_down)):
                raise
            none = result_of(AiReply([], TURNED_DOWN, None, None, None, []))
            return none | {"failure": f"Anthropic turned down the request: {error}"}

    async def save_all() -> Lost | None:
        return await save(
            write,
            log,
            retry="The run could not save its replies. It tries again in %d s.",
            lost="The run could not save its last replies.",
        )

    async def keep(line: Call, ended: Call) -> None:
        # Each write has all replies, so the next one also saves a reply whose own write failed.
        saved.append(line | ended)
        if isinstance(await save_all(), Lost):
            raise OSError("The run could not save a paid reply")

    async def work() -> None:
        nonlocal failed
        while waiting:
            for line in waiting.pop(0):
                if failed or spent_on(saved) >= ceiling:
                    return
                try:
                    await keep(line, await result(line))
                except CancelledWithReply as cancelled:
                    # Someone stopped the command. The reply so far is paid.
                    await keep(line, result_of(cancelled.reply))
                    raise
                except Exception:
                    failed = True
                    raise
            print(f"{len(saved)} of {len(lines)} calls, ${spent_on(saved):.4f} so far.", flush=True)

    # A task group would cancel the other calls after an error, and break off their paid replies.
    try:
        ends = await asyncio.gather(*(work() for _ in range(AT_ONCE)), return_exceptions=True)
    except asyncio.CancelledError:
        # Ctrl+C also ends the wait of a save that tries again, so its reply can have no line yet.
        await save_all()
        raise
    error = next((end for end in ends if isinstance(end, Exception)), None)
    if error and saved and saved[-1]["stop_reason"] == TURNED_DOWN:
        # No reply came after these calls, so their fault can be a general one. They go out again.
        while saved and saved[-1]["stop_reason"] == TURNED_DOWN:
            saved.pop()
        await save_all()
    return error


def used(reply: AiReply) -> Call:
    """What each reply adds to its line of the ledger: who served it, its tokens, and its cost."""
    tokens = ledger.usage(reply.attempts)
    return {
        "model_served": reply.model,
        "stop_reason": reply.stop_reason,
        "refusal_category": reply.refusal_category,
        "refusal_explanation": reply.refusal_explanation,
        **tokens,
        "thinking_tokens": reply.thinking_tokens,
        "cost": str(tokens["cost"]),
    }


def spent_on(calls: Iterable[Call]) -> Decimal:
    return sum((Decimal(call["cost"]) for call in calls), Decimal(0))


def write_json(file: Path, value: object) -> None:
    write_whole(file, json.dumps(value) + "\n")


def read_json(file: Path) -> Any:
    return json.loads(file.read_text(encoding="utf-8"))


def write_lines(file: Path, lines: Sequence[Call]) -> None:
    write_whole(file, "".join(json.dumps(line) + "\n" for line in lines))


def write_whole(file: Path, text: str) -> None:
    """Replaces the file in one step, so that a crash never leaves half of it."""
    part = file.with_name(f"{file.name}.part")
    part.write_text(text, encoding="utf-8", newline="\n")
    part.replace(file)


def read_lines(file: Path) -> list[Call]:
    """The saved calls of a run. A run that stopped early has no file."""
    if not file.exists():
        return []
    return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]


def dollars(text: str) -> Decimal:
    """The type of an option on the command line."""
    try:
        amount = Decimal(text)
    except InvalidOperation:
        amount = Decimal(0)
    if not amount.is_finite() or amount <= 0:
        raise argparse.ArgumentTypeError(f"{text} is not an amount, such as 3 or 2.50")
    return amount


def tokens(text: str) -> int:
    """The type of an option on the command line."""
    if not text.isdecimal() or int(text) == 0:
        raise argparse.ArgumentTypeError(f"{text} is not a number of tokens, such as 2000")
    return int(text)
