"""Runs the test set of the judge. See README.md in this folder.

Run it in server/: uv run --env-file ../.env python -m judge_set <action> ...
  estimate [--repeats N]             shows the number of calls and a cautious cost, and sends nothing
  run --ceiling DOLLARS [--repeats N]  [paid] sends the set in one batch, waits, and writes the report
  collect                            waits for a run that stopped after it sent its batch
  compare                            prints a table of all runs with a report
To test another judge than the server's, give estimate and run --model NAME or --effort LEVEL.
For another model or effort level than the measured one, they also need --output-tokens N, the
output to expect for each call.
"""

import argparse
import asyncio
import json
import shutil
import sys
from dataclasses import replace
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import get_args

from judge_set.answers import SET_FOLDER, SetAnswer, load
from judge_set.report import Call, comparison, report
from suro import judge, ledger
from suro.outside import AiReply, AiRequest, Attempt, Batches, Clock, Effort, NotSent, SystemClock
from suro.outside.batches import AnthropicBatches

POLL_SECONDS = 30
# The files of a run: its claim, what it sent, and its ledger.
CLAIM = "batch.json"
SENT = "sent.gen.jsonl"
CALLS = "calls.gen.jsonl"
# A batch costs half the price of direct calls.
BATCH_SHARE = Decimal("0.5")
# For the estimate, on the high side: a real call had 115 output tokens on average. That was
# measured on this model and effort level only.
CHARACTERS_PER_TOKEN = 3
OUTPUT_TOKENS = 400
MEASURED = ("claude-sonnet-5-5", "high")


def call_id(answer: SetAnswer, repeat: int) -> str:
    return f"{answer.id}_{repeat}"


def item_id(run: Path, call: str) -> str:
    """The ID of a call in its batch. It names the run, so no other run has the same one."""
    return f"{run.name}_{call}"


def requests_of(
    answers: list[SetAnswer], repeats: int, model: str | None = None, effort: Effort | None = None
) -> dict[str, AiRequest]:
    """The requests of the server's judge, or of one on another model or effort level.

    All of them have the same system text, so it is cached. The judge reads the same text.
    """
    return {
        call_id(answer, repeat): replace(
            judge.request(answer.to_judge),
            model=model or judge.MODEL,
            effort=effort or judge.EFFORT,
            cache_system=True,
        )
        for repeat in range(1, repeats + 1)
        for answer in answers
    }


def estimate(requests: dict[str, AiRequest], output_tokens: int = OUTPUT_TOKENS) -> Decimal:
    total = Decimal(0)
    for request in requests.values():
        text = json.dumps([request.messages, request.output_schema])
        tokens = len(text) // CHARACTERS_PER_TOKEN
        system = len(request.system) // CHARACTERS_PER_TOKEN
        # In a batch, nobody knows which calls hit the cache. A miss pays for a write.
        read, written = (0, system) if request.cache_system else (system, 0)
        attempt = Attempt(request.model, tokens + read, output_tokens, written, 0)
        total += ledger.cost(attempt) * BATCH_SHARE
    return total


def open_run(runs: Path) -> Path | None:
    """A run that sent its batch, or tried to, and has no report."""
    return next(
        (path.parent for path in runs.glob(f"*/{CLAIM}") if not finished(path.parent)), None
    )


def finished(run: Path) -> bool:
    return (run / "report.gen.md").exists()


def new_run(runs: Path, clock: Clock) -> Path:
    day = clock.now().date().isoformat()
    number = 1
    while (runs / f"{day}-{number}").exists():
        number += 1
    return runs / f"{day}-{number}"


def show_estimate(requests: dict[str, AiRequest], output_tokens: int | None) -> Decimal:
    asked = next((request.model, request.effort) for request in requests.values())
    if output_tokens is None and asked != MEASURED:
        sys.exit(
            f"This judge runs on {asked[0]} at {asked[1]} effort. The estimate was measured "
            f"on {MEASURED[0]} at {MEASURED[1]} effort, so it can be too low. Give the output "
            "tokens to expect for each call with --output-tokens. Nothing was sent."
        )
    expected = estimate(requests, output_tokens or OUTPUT_TOKENS)
    print(
        f"{len(requests)} calls for about ${expected:.2f}, by a cautious estimate. They go out in "
        "one batch, at half the price of direct calls."
    )
    return expected


async def send(
    batches: Batches,
    clock: Clock,
    folder: Path,
    ceiling: Decimal,
    repeats: int,
    output_tokens: int | None,
    model: str | None,
    effort: Effort | None,
) -> Path:
    runs = folder / "runs"
    if waiting := open_run(runs):
        read_claim(waiting)
        sys.exit(f"The run {waiting.name} has no report yet. Use the action collect first.")
    answers = load(folder)
    requests = requests_of(answers, repeats, model, effort)
    if show_estimate(requests, output_tokens) > ceiling:
        sys.exit(f"That is over the ceiling of ${ceiling}. Nothing was sent.")
    run = new_run(runs, clock)
    run.mkdir(parents=True)
    # The judge or the set can change before the batch ends, so the run keeps what it sent.
    write_lines(run / SENT, sent_lines(answers, requests, repeats))
    # The claim comes before the paid call. If the answer to the call is lost, the claim stays.
    claim = {"batch_id": None, "ceiling": str(ceiling)}
    write_json(run / CLAIM, claim)
    try:
        batch_id = await batches.send({item_id(run, key): r for key, r in requests.items()})
    except NotSent as error:
        shutil.rmtree(run)
        sys.exit(f"Nothing was sent: {error}")
    print(f"Sent the batch {batch_id} of the run {run.name}.")
    write_json(run / CLAIM, claim | {"batch_id": batch_id})
    return run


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


def write_lines(file: Path, lines: list[Call]) -> None:
    text = "".join(json.dumps(line) + "\n" for line in lines)
    file.write_text(text, encoding="utf-8", newline="\n")


def read_lines(file: Path) -> list[Call]:
    return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]


def read_claim(run: Path) -> tuple[str, Decimal]:
    """The ID of the batch of a run, and its ceiling. It ends the command if the ID is lost."""
    claim = json.loads((run / CLAIM).read_text(encoding="utf-8"))
    if claim["batch_id"] is None:
        sys.exit(
            f"The run {run.name} does not know whether its batch was sent. Look for the batch in "
            f"the Claude Console. If it is there, put its ID into {run / CLAIM}. If it is "
            f"not there, delete the folder {run}."
        )
    return claim["batch_id"], Decimal(claim["ceiling"])


async def collect(batches: Batches, run: Path, poll_seconds: float) -> None:
    batch_id, ceiling = read_claim(run)
    while (replies := await batches.replies(batch_id)) is None:
        print("The batch is in progress.", flush=True)
        await asyncio.sleep(poll_seconds)
    sent = read_lines(run / SENT)
    if not any(item_id(run, line["id"]) in replies for line in sent):
        sys.exit(
            f"The batch {batch_id} is of another run, and not of {run.name}. Put the right ID into "
            f"{run / CLAIM}."
        )
    calls = [
        line | result_of(replies.get(item_id(run, line["id"]), "missing in the batch"))
        for line in sent
    ]
    write_lines(run / CALLS, calls)
    written = report(run.name, calls, ceiling)
    # The report comes after the calls: a run with a report is finished.
    (run / "report.gen.md").write_text(written, encoding="utf-8", newline="\n")
    # Each line of it is in the file of the calls now.
    (run / SENT).unlink()
    print(f"The report is in {run / 'report.gen.md'}.")


def result_of(reply: AiReply | str) -> Call:
    """What a call adds to its line of the ledger: the verdict, or why it has none, and the cost."""
    # An item of the batch with no reply has only its reason, and it costs nothing.
    served = None if isinstance(reply, str) else reply
    read = reply if isinstance(reply, str) else judge.read(reply)
    used = ledger.usage(served.attempts if served else [])
    return (
        {"verdict": None, "reason": None, "hint": None, "failure": None}
        | ({"failure": read} if isinstance(read, str) else read.model_dump())
        | {
            "model_served": served and served.model,
            "stop_reason": served and served.stop_reason,
            "refusal_category": served and served.refusal_category,
            "refusal_explanation": served and served.refusal_explanation,
        }
        | used
        | {"cost": str(used["cost"] * BATCH_SHARE)}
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


async def main(
    arguments: list[str], batches: Batches, clock: Clock, folder: Path, poll_seconds: float
) -> None:
    parser = argparse.ArgumentParser(prog="judge_set", description=__doc__)
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    actions = parser.add_subparsers(dest="action", required=True)
    for name in ("estimate", "run"):
        action = actions.add_parser(name)
        action.add_argument("--repeats", type=int, choices=range(1, 6), default=1)
        action.add_argument("--output-tokens", type=tokens)
        # A model with no price would count at the highest prices.
        action.add_argument("--model", choices=list(ledger.PRICES))
        action.add_argument("--effort", choices=get_args(Effort))
    actions.choices["run"].add_argument("--ceiling", type=dollars, required=True)
    actions.add_parser("collect")
    actions.add_parser("compare")
    given = parser.parse_args(arguments)

    if given.action == "estimate":
        requests = requests_of(load(folder), given.repeats, given.model, given.effort)
        show_estimate(requests, given.output_tokens)
        return
    if given.action == "compare":
        compare(folder / "runs")
        return
    if given.action == "run":
        run = await send(
            batches,
            clock,
            folder,
            given.ceiling,
            given.repeats,
            given.output_tokens,
            given.model,
            given.effort,
        )
    elif not (run := open_run(folder / "runs")):
        sys.exit("No run waits for its batch.")
    await collect(batches, run, poll_seconds)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:], AnthropicBatches(), SystemClock(), SET_FOLDER, POLL_SECONDS))
