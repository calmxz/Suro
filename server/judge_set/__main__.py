"""Runs the test set of the judge. See README.md in this folder.

Run it in server/: uv run --env-file ../.env python -m judge_set <action> ...
  estimate [--repeats N]             shows the number of calls and a cautious cost, and sends nothing
  run --ceiling DOLLARS [--repeats N]  [paid] sends the set in one batch, waits, and writes the report
  collect                            waits for a run that stopped after it sent its batch
"""

import argparse
import asyncio
import json
import shutil
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

from judge_set.answers import SET_FOLDER, SetAnswer, load
from judge_set.report import Call, report
from suro import judge, ledger
from suro.outside import AiReply, AiRequest, Attempt, Batches, Clock, NotSent, SystemClock
from suro.outside.batches import AnthropicBatches

POLL_SECONDS = 30
# The files of a run: its claim, and what it sent.
CLAIM = "batch.json"
SENT = "sent.gen.jsonl"
# A batch costs half the price of direct calls.
BATCH_SHARE = Decimal("0.5")
# For the estimate, on the high side: a real call had 115 output tokens on average.
CHARACTERS_PER_TOKEN = 3
OUTPUT_TOKENS = 400


def call_id(answer: SetAnswer, repeat: int) -> str:
    return f"{answer.id}_{repeat}"


def requests_of(answers: list[SetAnswer], repeats: int) -> dict[str, AiRequest]:
    return {
        call_id(answer, repeat): judge.request(answer.to_judge)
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


def show_estimate(requests: dict[str, AiRequest]) -> Decimal:
    expected = estimate(requests)
    print(
        f"{len(requests)} calls for about ${expected:.2f}, by a cautious estimate. They go out in "
        "one batch, at half the price of direct calls."
    )
    return expected


async def send(
    batches: Batches, clock: Clock, folder: Path, ceiling: Decimal, repeats: int
) -> Path:
    runs = folder / "runs"
    if waiting := open_run(runs):
        read_claim(waiting)
        sys.exit(f"The run {waiting.name} has no report yet. Use the action collect first.")
    answers = load(folder)
    requests = requests_of(answers, repeats)
    if show_estimate(requests) > ceiling:
        sys.exit(f"That is over the ceiling of ${ceiling}. Nothing was sent.")
    run = new_run(runs, clock)
    run.mkdir(parents=True)
    # The judge or the set can change before the batch ends, so the run keeps what it sent.
    write_lines(run / SENT, sent_lines(answers, requests, repeats))
    # The claim comes before the paid call. If the answer to the call is lost, the claim stays.
    claim = {"batch_id": None, "ceiling": str(ceiling)}
    write_json(run / CLAIM, claim)
    try:
        batch_id = await batches.send(requests)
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
    sent = (run / SENT).read_text(encoding="utf-8").splitlines()
    calls = [
        line | result_of(replies.get(line["id"], "missing in the batch"))
        for line in map(json.loads, sent)
    ]
    write_lines(run / "calls.gen.jsonl", calls)
    written = report(run.name, calls, ceiling)
    # The report comes after the calls: a run with a report is finished.
    (run / "report.gen.md").write_text(written, encoding="utf-8", newline="\n")
    # Each line of it is in the file of the calls now.
    (run / SENT).unlink()
    print(f"The report is in {run / 'report.gen.md'}.")


def result_of(reply: AiReply | str) -> Call:
    """What a call adds to its line of the ledger: the verdict, or why it has none, and the cost."""
    none = {"verdict": None, "reason": None, "hint": None, "failure": None}
    if isinstance(reply, str):
        # An item of the batch with no reply costs nothing.
        return none | {
            "failure": reply,
            "model_served": None,
            "stop_reason": None,
            "refusal_category": None,
            "refusal_explanation": None,
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_write_tokens": 0,
            "cache_read_tokens": 0,
            "cost": "0",
        }
    read = judge.read(reply)
    attempts = reply.attempts
    return (
        none
        | ({"failure": read} if isinstance(read, str) else read.model_dump())
        | {
            "model_served": reply.model,
            "stop_reason": reply.stop_reason,
            "refusal_category": reply.refusal_category,
            "refusal_explanation": reply.refusal_explanation,
            "input_tokens": sum(a.input_tokens for a in attempts),
            "output_tokens": sum(a.output_tokens for a in attempts),
            "cache_write_tokens": sum(a.cache_write_tokens for a in attempts),
            "cache_read_tokens": sum(a.cache_read_tokens for a in attempts),
            "cost": str(sum((ledger.cost(a) for a in attempts), Decimal(0)) * BATCH_SHARE),
        }
    )


def dollars(text: str) -> Decimal:
    try:
        amount = Decimal(text)
    except InvalidOperation:
        amount = Decimal(0)
    if not amount.is_finite() or amount <= 0:
        raise argparse.ArgumentTypeError(f"{text} is not an amount, such as 3 or 2.50")
    return amount


async def main(
    arguments: list[str], batches: Batches, clock: Clock, folder: Path, poll_seconds: float
) -> None:
    parser = argparse.ArgumentParser(prog="judge_set", description=__doc__)
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    actions = parser.add_subparsers(dest="action", required=True)
    for name in ("estimate", "run"):
        action = actions.add_parser(name)
        action.add_argument("--repeats", type=int, choices=range(1, 6), default=1)
    actions.choices["run"].add_argument("--ceiling", type=dollars, required=True)
    actions.add_parser("collect")
    given = parser.parse_args(arguments)

    if given.action == "estimate":
        show_estimate(requests_of(load(folder), given.repeats))
        return
    if given.action == "run":
        run = await send(batches, clock, folder, given.ceiling, given.repeats)
    elif not (run := open_run(folder / "runs")):
        sys.exit("No run waits for its batch.")
    await collect(batches, run, poll_seconds)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:], AnthropicBatches(), SystemClock(), SET_FOLDER, POLL_SECONDS))
