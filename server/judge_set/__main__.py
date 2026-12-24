"""Runs the test set of the judge. See README.md in this folder.

Run it in server/: uv run --env-file ../.env python -m judge_set <action> ...
  estimate [--repeats N]             shows the number of calls and a cautious cost, and sends nothing
  run --ceiling DOLLARS [--repeats N]  [paid] sends the set in one batch, waits, and writes the report
  collect                            waits for a run that stopped after it sent its batch
"""

import argparse
import asyncio
import json
import sys
from decimal import Decimal
from pathlib import Path
from typing import Protocol

from judge_set.answers import SET_FOLDER, SetAnswer, load
from judge_set.report import Call, report
from suro import judge, ledger
from suro.outside import AiReply, AiRequest, Attempt, Clock, SystemClock
from suro.outside.batches import AnthropicBatches

POLL_SECONDS = 30
# A batch costs half the price of direct calls.
BATCH_SHARE = Decimal("0.5")
# For the estimate, on the high side: a real call had 115 output tokens on average.
CHARACTERS_PER_TOKEN = 3
OUTPUT_TOKENS = 400


class Batches(Protocol):
    async def send(self, requests: dict[str, AiRequest]) -> str: ...

    async def replies(self, batch_id: str) -> dict[str, AiReply | str] | None: ...


def requests_of(answers: list[SetAnswer], repeats: int) -> dict[str, AiRequest]:
    return {
        f"{answer.id}_{repeat}": judge.request(answer.to_judge)
        for repeat in range(1, repeats + 1)
        for answer in answers
    }


def estimate(requests: dict[str, AiRequest]) -> Decimal:
    total = Decimal(0)
    for request in requests.values():
        text = request.system + json.dumps([request.messages, request.output_schema])
        tokens = len(text) // CHARACTERS_PER_TOKEN
        total += ledger.cost(Attempt(request.model, tokens, OUTPUT_TOKENS, 0, 0)) * BATCH_SHARE
    return total


def open_run(runs: Path) -> Path | None:
    """A run that sent its batch, or tried to, and has no report."""
    return next(
        (path.parent for path in runs.glob("*/batch.json") if not finished(path.parent)), None
    )


def finished(run: Path) -> bool:
    return (run / "report.gen.md").exists()


def new_run(runs: Path, clock: Clock) -> Path:
    day = clock.now().date().isoformat()
    number = 1
    while (runs / f"{day}-{number}").exists():
        number += 1
    return runs / f"{day}-{number}"


async def send(
    batches: Batches, clock: Clock, folder: Path, ceiling: Decimal, repeats: int
) -> Path:
    runs = folder / "runs"
    if waiting := open_run(runs):
        batch_of(waiting)
        sys.exit(f"The run {waiting.name} has no report yet. Use the action collect first.")
    requests = requests_of(load(folder), repeats)
    expected = estimate(requests)
    print(f"{len(requests)} calls, at most about ${expected:.2f}.")
    if expected > ceiling:
        sys.exit(f"That is over the ceiling of ${ceiling}. Nothing was sent.")
    run = new_run(runs, clock)
    run.mkdir(parents=True)
    # The claim comes before the paid call. If the answer to the call is lost, the claim stays.
    claim = {"batch_id": None, "repeats": repeats}
    write_json(run / "batch.json", claim)
    batch_id = await batches.send(requests)
    write_json(run / "batch.json", claim | {"batch_id": batch_id})
    print(f"Sent the batch {batch_id} of the run {run.name}.")
    return run


def write_json(file: Path, value: object) -> None:
    file.write_text(json.dumps(value) + "\n", encoding="utf-8", newline="\n")


def batch_of(run: Path) -> tuple[str, int]:
    """The ID of the batch of a run, and its repeats. It ends the command if the ID is lost."""
    batch = json.loads((run / "batch.json").read_text(encoding="utf-8"))
    if batch["batch_id"] is None:
        sys.exit(
            f"The run {run.name} does not know whether its batch was sent. Look for the batch in "
            f"the Claude Console. If it is there, put its ID into {run / 'batch.json'}. If it is "
            f"not there, delete the folder {run}."
        )
    return batch["batch_id"], batch["repeats"]


async def collect(batches: Batches, folder: Path, run: Path, poll_seconds: float) -> None:
    batch_id, repeats = batch_of(run)
    while (replies := await batches.replies(batch_id)) is None:
        print("The batch is in progress.", flush=True)
        await asyncio.sleep(poll_seconds)
    answers = load(folder)
    requests = requests_of(answers, repeats)
    calls = [
        call_line(answer, repeat, requests[key], replies.get(key, "missing in the batch"))
        for repeat in range(1, repeats + 1)
        for answer in answers
        for key in [f"{answer.id}_{repeat}"]
    ]
    text = "".join(json.dumps(call, ensure_ascii=False) + "\n" for call in calls)
    (run / "calls.gen.jsonl").write_text(text, encoding="utf-8", newline="\n")
    written = report(run.name, calls, answers, repeats)
    # The report comes last: a run with a report is finished.
    (run / "report.gen.md").write_text(written, encoding="utf-8", newline="\n")
    print(f"The report is in {run / 'report.gen.md'}.")


def call_line(answer: SetAnswer, repeat: int, request: AiRequest, reply: AiReply | str) -> Call:
    """The line of the ledger for one call, with its verdict."""
    line: Call = {
        "answer": answer.id,
        "repeat": repeat,
        "kind": answer.kind,
        "correct": answer.correct,
        "verdict": None,
        "reason": None,
        "hint": None,
        "failure": None,
        "model_asked": request.model,
        "effort": request.effort,
        "model_served": None,
        "stop_reason": None,
        "refusal_category": None,
        "input_tokens": 0,
        "output_tokens": 0,
        "cost": "0",
    }
    if isinstance(reply, str):
        # An item of the batch with no reply costs nothing.
        return line | {"failure": reply}
    line |= {
        "model_served": reply.model,
        "stop_reason": reply.stop_reason,
        "refusal_category": reply.refusal_category,
        "input_tokens": sum(attempt.input_tokens for attempt in reply.attempts),
        "output_tokens": sum(attempt.output_tokens for attempt in reply.attempts),
        "cost": str(sum((ledger.cost(a) for a in reply.attempts), Decimal(0)) * BATCH_SHARE),
    }
    read = judge.read(reply)
    if isinstance(read, str):
        return line | {"failure": read}
    return line | read.model_dump()


async def main(
    arguments: list[str], batches: Batches, clock: Clock, folder: Path, poll_seconds: float
) -> None:
    parser = argparse.ArgumentParser(prog="judge_set", description=__doc__)
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    actions = parser.add_subparsers(dest="action", required=True)
    for name in ("estimate", "run"):
        action = actions.add_parser(name)
        action.add_argument("--repeats", type=int, choices=range(1, 6), default=1)
    actions.choices["run"].add_argument("--ceiling", type=Decimal, required=True)
    actions.add_parser("collect")
    given = parser.parse_args(arguments)

    if given.action == "estimate":
        requests = requests_of(load(folder), given.repeats)
        print(f"{len(requests)} calls, at most about ${estimate(requests):.2f}.")
        return
    if given.action == "run":
        run = await send(batches, clock, folder, given.ceiling, given.repeats)
    elif not (run := open_run(folder / "runs")):
        sys.exit("No run waits for its batch.")
    await collect(batches, folder, run, poll_seconds)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:], AnthropicBatches(), SystemClock(), SET_FOLDER, POLL_SECONDS))
