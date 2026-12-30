"""Runs the test set of the judge. See README.md in this folder.

Run it in server/: uv run --env-file ../.env python -m judge_set <action> ...
  estimate [--repeats N]               shows the likely cost and the worst cost, and sends nothing
  run --ceiling DOLLARS [--repeats N]  [paid] sends the set, and writes the report. It stops at the ceiling
  continue [--ceiling DOLLARS]         [paid] sends what is left of a run that stopped
  compare                              prints a table of all runs with a report
To test another judge than the server's, give estimate and run --model NAME or --effort LEVEL.
For another model or effort level than the measured one, estimate also needs --output-tokens N, the
output to expect for each call.
"""

import argparse
import asyncio
import hashlib
import json
import sys
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import replace
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, get_args

from judge_set.answers import SET_FOLDER, SetAnswer, load
from judge_set.report import Call, comparison, report
from suro import ledger
from suro.judge import judge
from suro.outside import (
    Ai,
    AiReply,
    AiRequest,
    Attempt,
    CancelledWithReply,
    Clock,
    Effort,
    SystemClock,
)
from suro.outside.anthropic import AnthropicAi, message_params
from suro.sessions.session_name import one_line

# The files of a run: how it started, and its ledger.
START = "run.json"
CALLS = "calls.gen.jsonl"
# The calls in progress at the same time. A run can go over its ceiling by their cost.
AT_ONCE = 4
# For the estimate, measured in the runs of 2026-12-28 on this model and effort level only. A call
# had 222 output tokens on average.
CHARACTERS_PER_TOKEN = 3
LIKELY_OUTPUT_TOKENS = 222
WORST_OUTPUT_TOKENS = 400
MEASURED = ("claude-sonnet-5-6", "medium")


def call_id(answer: SetAnswer, repeat: int) -> str:
    return f"{answer.id}_{repeat}"


def requests_of(
    answers: list[SetAnswer], repeats: int, model: str | None = None, effort: Effort | None = None
) -> dict[str, AiRequest]:
    """The requests of the server's judge, or of one on another model or effort level.

    They have no fallback, so that each verdict is one of the model that was asked.
    """
    return {
        call_id(answer, repeat): replace(
            judge.request(answer.to_judge),
            model=model or judge.MODEL,
            effort=effort or judge.EFFORT,
            fallback=False,
        )
        for repeat in range(1, repeats + 1)
        for answer in answers
    }


def likely_cost(requests: dict[str, AiRequest], output_tokens: int) -> Decimal:
    """The first call on the same pages stores them, and each other call finds what is stored."""
    total = Decimal(0)
    stored = set()
    for request in requests.values():
        pages, rest = (block["text"] for block in request.messages[0]["content"])
        written = 0 if pages in stored else tokens_in(pages)
        stored.add(pages)
        read = tokens_in(request.system) + tokens_in(pages) - written
        new = tokens_in(rest) + tokens_in(json.dumps(request.output_schema))
        total += ledger.cost(Attempt(request.model, new, output_tokens, written, read))
    return total


def worst_cost(requests: dict[str, AiRequest], output_tokens: int) -> Decimal:
    """No call finds stored text, and each one pays to store all that it sends."""
    total = Decimal(0)
    for request in requests.values():
        text = json.dumps([request.messages, request.output_schema])
        written = tokens_in(text) + tokens_in(request.system)
        total += ledger.cost(Attempt(request.model, 0, output_tokens, written, 0))
    return total


def tokens_in(text: str) -> int:
    return len(text) // CHARACTERS_PER_TOKEN


def open_run(runs: Path) -> Path | None:
    """A run that started, and has no report."""
    return next(
        (path.parent for path in runs.glob(f"*/{START}") if not finished(path.parent)), None
    )


def finished(run: Path) -> bool:
    return (run / "report.gen.md").exists()


def new_run(runs: Path, clock: Clock) -> Path:
    day = clock.now().date().isoformat()
    number = 1
    while (runs / f"{day}-{number}").exists():
        number += 1
    return runs / f"{day}-{number}"


def show_estimate(requests: dict[str, AiRequest], output_tokens: int | None) -> None:
    asked = next((request.model, request.effort) for request in requests.values())
    if output_tokens is None and asked != MEASURED:
        sys.exit(
            f"This judge runs on {asked[0]} at {asked[1]} effort. The estimate was measured "
            f"on {MEASURED[0]} at {MEASURED[1]} effort, so it can be too low. Give the output "
            "tokens to expect for each call with --output-tokens."
        )
    likely = likely_cost(requests, output_tokens or LIKELY_OUTPUT_TOKENS)
    worst = worst_cost(requests, output_tokens or WORST_OUTPUT_TOKENS)
    print(
        f"{len(requests)} calls.\n"
        f"Likely cost: ${likely:.2f}. The first call on the same pages stores them, and each other "
        "call finds the stored text.\n"
        f"Worst cost: ${worst:.2f}. No call finds stored text."
    )


async def start(ai: Ai, clock: Clock, folder: Path, given: argparse.Namespace) -> None:
    runs = folder / "runs"
    if waiting := open_run(runs):
        sys.exit(f"The run {waiting.name} has no report yet. Use the action continue first.")
    asked = {"repeats": given.repeats, "model": given.model, "effort": given.effort}
    lines, requests = calls_of(folder, asked)
    run = new_run(runs, clock)
    run.mkdir(parents=True)
    started = asked | {"ceiling": str(given.ceiling), "sends": fingerprint(lines, requests)}
    write_json(run / START, started)
    await finish(ai, run, lines, requests, given.ceiling)


async def go_on(ai: Ai, folder: Path, ceiling: Decimal | None) -> None:
    """Sends what is left of the run that stopped."""
    if not (run := open_run(folder / "runs")):
        sys.exit("No run waits to continue.")
    started = json.loads((run / START).read_text(encoding="utf-8"))
    lines, requests = calls_of(folder, started)
    if fingerprint(lines, requests) != started["sends"]:
        sys.exit(
            f"The judge or the set changed since the run {run.name} started, and one run cannot "
            "mix the two. Nothing was sent. Undo the change to continue the run, or delete the "
            f"folder {run} to give the run up."
        )
    if ceiling:
        write_json(run / START, started | {"ceiling": str(ceiling)})
    drop_half_a_line(run / CALLS)
    await finish(ai, run, lines, requests, ceiling or Decimal(started["ceiling"]))


def calls_of(folder: Path, asked: dict[str, Any]) -> tuple[list[Call], dict[str, AiRequest]]:
    """Each call of a run: what its line of the ledger says before the reply, and its request."""
    answers = load(folder)
    requests = requests_of(answers, asked["repeats"], asked["model"], asked["effort"])
    return sent_lines(answers, requests, asked["repeats"]), requests


def fingerprint(lines: list[Call], requests: dict[str, AiRequest]) -> str:
    """It changes with each change to what the run sends, or to a correct verdict."""
    sends = [lines, [message_params(request) for request in requests.values()]]
    return hashlib.sha256(json.dumps(sends).encode()).hexdigest()


async def finish(
    ai: Ai, run: Path, lines: list[Call], requests: dict[str, AiRequest], ceiling: Decimal
) -> None:
    """Sends each call with no saved line. When all have one, it writes the report."""
    error = await send_rest(ai, run, lines, requests, ceiling)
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
        higher = "" if error else " --ceiling <a higher ceiling, for the whole run>"
        sys.exit(
            f"{why} It cost ${spent:.4f} so far, and {left} of {len(lines)} calls are left. To "
            f"continue it: uv run --env-file ../.env python -m judge_set continue{higher}"
        )
    # The calls ended in any order, and the report has them in the order of the set.
    written = report(run.name, [saved[line["id"]] for line in lines], ceiling)
    (run / "report.gen.md").write_text(written, encoding="utf-8", newline="\n")
    print(f"The report is in {run / 'report.gen.md'}.")


async def send_rest(
    ai: Ai, run: Path, lines: list[Call], requests: dict[str, AiRequest], ceiling: Decimal
) -> Exception | None:
    """Sends the calls until none is left, the ceiling is reached, or one fails.

    It returns the first error. The calls in progress always end, and each reply is saved.
    """
    saved = read_lines(run / CALLS)
    done = {call["id"] for call in saved}
    spent = spent_on(saved)
    failed = False
    # The calls of one question go one after the other, so that they find its stored pages.
    questions: dict[str, list[Call]] = defaultdict(list)
    for line in lines:
        if line["id"] not in done:
            questions[line["question"]].append(line)
    waiting = list(questions.values())

    def keep(line: Call, reply: AiReply) -> None:
        nonlocal spent
        call = line | result_of(reply)
        add_line(run / CALLS, call)
        done.add(call["id"])
        spent += Decimal(call["cost"])

    async def work() -> None:
        nonlocal failed
        while waiting:
            for line in waiting.pop(0):
                if failed or spent >= ceiling:
                    return
                try:
                    keep(line, await ai.send(requests[line["id"]]))
                except CancelledWithReply as cancelled:
                    # Someone stopped the command. The reply so far is paid.
                    keep(line, cancelled.reply)
                    raise
                except Exception:
                    failed = True
                    raise
            print(f"{len(done)} of {len(lines)} calls, ${spent:.4f} so far.", flush=True)

    # A task group would cancel the other calls after an error, and break off their paid replies.
    ends = await asyncio.gather(*(work() for _ in range(AT_ONCE)), return_exceptions=True)
    return next((end for end in ends if isinstance(end, Exception)), None)


def spent_on(calls: Iterable[Call]) -> Decimal:
    return sum((Decimal(call["cost"]) for call in calls), Decimal(0))


def sent_lines(
    answers: list[SetAnswer], requests: dict[str, AiRequest], repeats: int
) -> list[Call]:
    return [
        {
            "id": call_id(answer, repeat),
            "answer": answer.id,
            "repeat": repeat,
            "kind": answer.kind,
            "correct": answer.correct,
            "question": answer.to_judge.question,
            "text": answer.to_judge.answer,
            "model_asked": requests[call_id(answer, repeat)].model,
            "effort": requests[call_id(answer, repeat)].effort,
        }
        for repeat in range(1, repeats + 1)
        for answer in answers
    ]


def write_json(file: Path, value: object) -> None:
    file.write_text(json.dumps(value) + "\n", encoding="utf-8", newline="\n")


def add_line(file: Path, call: Call) -> None:
    with file.open("a", encoding="utf-8", newline="\n") as lines:
        lines.write(json.dumps(call) + "\n")


def read_lines(file: Path) -> list[Call]:
    """The saved calls of a run. A run that stopped early has no file."""
    if not file.exists():
        return []
    return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]


def drop_half_a_line(file: Path) -> None:
    """After a crash, the last line can be cut off. Its call goes out again."""
    if file.exists():
        whole, _, half = file.read_bytes().rpartition(b"\n")
        if half:
            file.write_bytes(whole + b"\n" if whole else b"")


def result_of(reply: AiReply) -> Call:
    """What a call adds to its line of the ledger: the verdict, or why it has none, and the cost."""
    read = judge.read(reply)
    used = ledger.usage(reply.attempts)
    return (
        {"verdict": None, "reason": None, "hint": None, "failure": None}
        | ({"failure": read} if isinstance(read, str) else read.model_dump())
        | {
            "model_served": reply.model,
            "stop_reason": reply.stop_reason,
            "refusal_category": reply.refusal_category,
            "refusal_explanation": reply.refusal_explanation,
        }
        | used
        | {"cost": str(used["cost"])}
    )


def compare(runs: Path) -> None:
    # By day, and then by number: run 10 of a day comes after run 9.
    done = sorted(
        filter(finished, runs.glob("*")), key=lambda run: (run.name[:10], len(run.name), run.name)
    )
    if not done:
        sys.exit("No run has a report yet.")
    print(comparison({run.name: read_lines(run / CALLS) for run in done}))


def dollars(text: str) -> Decimal:
    try:
        amount = Decimal(text)
    except InvalidOperation:
        amount = Decimal(0)
    if not amount.is_finite() or amount <= 0:
        raise argparse.ArgumentTypeError(f"{text} is not an amount, such as 3 or 2.50")
    return amount


def tokens(text: str) -> int:
    if not text.isdecimal() or int(text) == 0:
        raise argparse.ArgumentTypeError(f"{text} is not a number of tokens, such as 2000")
    return int(text)


async def main(arguments: list[str], ai: Ai, clock: Clock, folder: Path) -> None:
    parser = argparse.ArgumentParser(prog="judge_set", description=__doc__)
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    actions = parser.add_subparsers(dest="action", required=True)
    for name in ("estimate", "run"):
        action = actions.add_parser(name)
        action.add_argument("--repeats", type=int, choices=range(1, 6), default=1)
        # A model with no price would count at the highest prices.
        action.add_argument("--model", choices=list(ledger.PRICES))
        action.add_argument("--effort", choices=get_args(Effort))
    actions.choices["estimate"].add_argument("--output-tokens", type=tokens)
    actions.choices["run"].add_argument("--ceiling", type=dollars, required=True)
    actions.add_parser("continue").add_argument("--ceiling", type=dollars)
    actions.add_parser("compare")
    given = parser.parse_args(arguments)

    if given.action == "estimate":
        requests = requests_of(load(folder), given.repeats, given.model, given.effort)
        show_estimate(requests, given.output_tokens)
    elif given.action == "compare":
        compare(folder / "runs")
    elif given.action == "run":
        await start(ai, clock, folder, given)
    else:
        await go_on(ai, folder, given.ceiling)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:], AnthropicAi(), SystemClock(), SET_FOLDER))
