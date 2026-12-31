"""Runs the test set of the judge. See README.md in this folder.

Run it in server/: uv run --env-file ../.env python -m judge_set <action> ...
  estimate [--repeats N]               shows the likely cost and the worst cost, and sends nothing
  run --ceiling DOLLARS [--repeats N]  [paid] sends the set, and writes the report. It stops at the ceiling
  continue [--ceiling DOLLARS]         [paid] sends what is left of a run that stopped
    --keep-turned-down                 also keeps each request that is turned down as "no verdict"
  compare                              prints a table of all runs with a report
To test another judge than the server's, give estimate and run --model NAME or --effort LEVEL.
For another model or effort level than the measured one, estimate also needs --output-tokens N, the
output to expect for each call.
"""

import argparse
import asyncio
import json
import sys
from dataclasses import replace
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import Any, get_args

from judge_set.answers import SET_FOLDER, SetAnswer, load
from judge_set.report import comparison, report
from set_runs import (
    CALLS,
    Call,
    PaidSet,
    dollars,
    go_on,
    only_command,
    read_lines,
    start,
    tokens,
    write_whole,
)
from suro import ledger
from suro.judge import judge
from suro.outside import Ai, AiReply, AiRequest, Attempt, Clock, Effort, SystemClock
from suro.outside.anthropic import AnthropicAi

# For the estimate, measured in the runs of 2026-12-28 on this model and effort level only. The
# output tokens are for each call on average, and the worst ones are chosen with a margin.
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


def calls_of(folder: Path, asked: dict[str, Any]) -> tuple[list[Call], dict[str, AiRequest]]:
    """Each call of a run: what its line of the ledger says before the reply, and its request."""
    answers = load(folder)
    requests = requests_of(answers, asked["repeats"], asked["model"], asked["effort"])
    return sent_lines(answers, requests, asked["repeats"]), requests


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


def result_of(reply: AiReply) -> Call:
    """The verdict of a reply, or why it has none."""
    read = judge.read(reply)
    return {"verdict": None, "reason": None, "hint": None, "failure": None} | (
        {"failure": read} if isinstance(read, str) else read.model_dump()
    )


def write_report(run: Path, calls: list[Call], started: dict[str, Any]) -> None:
    write_whole(run / "report.gen.md", report(run.name, calls, Decimal(started["ceiling"])))
    print(f"The report is in {run / 'report.gen.md'}.")


def paid_set(folder: Path) -> PaidSet:
    return PaidSet(
        name="judge_set",
        tested="judge",
        runs=folder / "runs",
        end="report.gen.md",
        together="question",
        calls_of=partial(calls_of, folder),
        result_of=result_of,
        finish=write_report,
    )


def compare(judge_set: PaidSet) -> None:
    done = judge_set.done()
    if not done:
        sys.exit("No run has a report yet.")
    print(comparison({run.name: read_lines(run / CALLS) for run in done}))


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
    go_on_with = actions.add_parser("continue")
    go_on_with.add_argument("--ceiling", type=dollars)
    go_on_with.add_argument("--keep-turned-down", action="store_true")
    actions.add_parser("compare")
    given = parser.parse_args(arguments)

    if given.action == "estimate":
        requests = requests_of(load(folder), given.repeats, given.model, given.effort)
        show_estimate(requests, given.output_tokens)
    elif given.action == "compare":
        compare(paid_set(folder))
    else:
        with only_command(folder / "runs"):
            if given.action == "run":
                asked = {"repeats": given.repeats, "model": given.model, "effort": given.effort}
                await start(paid_set(folder), ai, clock, asked, given.ceiling)
            else:
                keep = given.keep_turned_down
                await go_on(paid_set(folder), ai, given.ceiling, keep_turned_down=keep)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:], AnthropicAi(), SystemClock(), SET_FOLDER))
