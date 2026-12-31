"""Runs the test set of the tutor. See README.md in this folder.

Run it in server/: uv run --env-file ../.env python -m tutor_set <action> ...
  export                    reads the moments from suro_dev, once, and sends nothing
  estimate                  shows the likely cost and the worst cost, and sends nothing
  run --ceiling DOLLARS     [paid] sends the calls, and writes the text for Gemini. It stops at the
                            ceiling, which also counts the replies that an earlier run paid
  continue [--ceiling DOLLARS]  [paid] sends what is left of a run that stopped
    --keep-turned-down      also keeps each request that is turned down as a call with no reply
  grade FILE                reads the answer of Gemini, and writes the report
Options of estimate and run:
  --repeats N               the replies to each moment: 2, or 5 before a change of the model
  --only S01,N02            only these moments, such as for a trial
  --model NAME, --effort LEVEL   another tutor than the server's
Option of run:
  --with RUN                also puts the replies of this earlier run into the text, mixed
"""

import argparse
import asyncio
import json
import sys
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import Any, get_args

from sqlalchemy import make_url

from set_runs import (
    CALLS,
    START,
    Call,
    PaidSet,
    dollars,
    go_on,
    only_command,
    read_json,
    read_lines,
    run_order,
    spent_on,
    start,
    tokens,
    write_whole,
)
from suro import ledger
from suro.database import Database
from suro.outside import Ai, AiReply, AiRequest, Attempt, Clock, Effort, SystemClock
from suro.outside.anthropic import AnthropicAi
from suro.replies import read
from suro.settings import COPY_DATABASE, LOCAL_DATABASE_URL
from suro.tutor import tutor
from tutor_set.export import export
from tutor_set.grader import TEXT, read_grades, to_grade, write_text
from tutor_set.moments import GRADED_ON, SET_FOLDER, calls_of, load
from tutor_set.report import report, table

REPORT = "report.gen.md"
# For the estimate, measured in the trial run of 2026-12-31 on this model and effort level only: 8
# calls with 2.7 to 3.3 characters in a token. A reply to a side question had about 300 output
# tokens, and one with a new question about 1,350. The likely number is the mean of a whole run.
CHARACTERS_PER_TOKEN = 3
LIKELY_OUTPUT_TOKENS = 700
WORST_OUTPUT_TOKENS = 2000
MEASURED = ("claude-sonnet-5-6", "low")


def result_of(reply: AiReply) -> Call:
    """What the learner would get of a reply: the message, and the question of a new try."""
    none = {"message": None, "new_question": None}
    fields = read(reply, "tutor", tutor.TutorReply)
    if isinstance(fields, str):
        return none | {"failure": fields}
    # The server throws these replies away too: see tutor_reply and message_with_question.
    if not fields.message.strip():
        return none | {"failure": "broken"}
    question = fields.new_try_question.strip()
    usable = question and fields.short_answer.strip() and fields.mastery_criterion.strip()
    return {
        "message": fields.message,
        "new_question": question if usable else None,
        "failure": None,
    }


def paid_set(folder: Path) -> PaidSet:
    return PaidSet(
        name="tutor_set",
        tested="tutor",
        runs=folder / "runs",
        end=TEXT,
        together="start",
        calls_of=partial(calls_of, folder),
        result_of=result_of,
        finish=write_for_gemini,
    )


def write_for_gemini(run: Path, calls: list[Call], started: dict[str, Any]) -> None:
    runs = {run.name: calls}
    if other := started["with"]:
        runs[other] = read_lines(run.parent / other / CALLS)
    write_text(run, runs)
    print(
        f"Paste {run / TEXT} into a new chat with Gemini, or attach it. Save the answer in a file, "
        "and then run: uv run python -m tutor_set grade <file>"
    )


def paid_already(runs: Path, lines: list[Call]) -> list[Call]:
    """The lines of these calls that have a usable reply of an earlier run.

    It is of the same request and the same repeat.
    """
    paid = {}
    for file in sorted(runs.glob(f"*/{CALLS}")):
        for call in read_lines(file):
            # A call with no usable reply, such as a refused one, goes out again.
            if to_grade(call) is not None:
                paid.setdefault((call["request"], call["repeat"]), (file.parent.name, call))
    found = []
    for line in lines:
        if (line["request"], line["repeat"]) in paid:
            name, call = paid[line["request"], line["repeat"]]
            found.append({"paid_in": name} | call | line)
    return found


def unusable_before(run: Path, calls: list[Call]) -> list[str]:
    """The ID of each call of an older run that sent one of these requests for no usable reply."""
    ids = {(call["request"], call["repeat"]): call["id"] for call in calls}
    return [
        ids[call["request"], call["repeat"]]
        for file in run.parent.glob(f"*/{CALLS}")
        if run_order(file.parent) < run_order(run)
        for call in read_lines(file)
        if to_grade(call) is None and (call["request"], call["repeat"]) in ids
    ]


def check_other(tutor_set: PaidSet, name: str, asked: dict[str, Any]) -> None:
    """Two runs can only be compared on the same moments, with one thing changed."""
    run = tutor_set.runs / name
    if run not in tutor_set.done():
        sys.exit(f"The run {name} does not exist, or it is not done. Nothing was sent.")
    lines, _ = tutor_set.calls_of(asked)
    other = {call["id"]: call for call in read_lines(run / CALLS)}

    def same(*fields: str) -> bool:
        return all(line[f] == other[line["id"]][f] for line in lines for f in fields)

    if {line["id"] for line in lines} != set(other) or not same(*GRADED_ON):
        sys.exit(f"The run {name} has other moments, repeats, or parts. Nothing was sent.")
    if not same("reads") and not same("model_asked", "effort"):
        sys.exit(
            f"The run {name} has another model or effort level, and also other instructions or "
            "notes. A comparison could not tell which one made a difference. Nothing was sent."
        )


def show_estimate(folder: Path, asked: dict[str, Any], output_tokens: int | None) -> None:
    lines, requests = calls_of(folder, asked)
    model, effort = lines[0]["model_asked"], lines[0]["effort"]
    if output_tokens is None and (model, effort) != MEASURED:
        sys.exit(
            f"This tutor runs on {model} at {effort} effort. The estimate was measured on "
            f"{MEASURED[0]} at {MEASURED[1]} effort, so it can be too low. Give the output tokens "
            "to expect for each call with --output-tokens."
        )
    found = paid_already(folder / "runs", lines)
    paid = {line["id"] for line in found}
    new = [requests[line["id"]] for line in lines if line["id"] not in paid]
    likely = cost_of(new, output_tokens or LIKELY_OUTPUT_TOKENS, stored=True)
    worst = cost_of(new, output_tokens or WORST_OUTPUT_TOKENS, stored=False)
    print(
        f"{len(lines)} calls. An earlier run paid {len(paid)} of them, so {len(new)} go out.\n"
        f"Likely cost of these: ${likely:.2f}. A call finds the text that an earlier one stored.\n"
        f"Worst cost of these: ${worst:.2f}. No call finds stored text.\n"
        f"The ceiling also counts the ${spent_on(found):.2f} that is paid already."
    )


def cost_of(requests: list[AiRequest], output_tokens: int, *, stored: bool) -> Decimal:
    """What is stored is each first message, and each whole request."""
    total = Decimal(0)
    seen = set()
    for request in requests:
        fixed = request.system + json.dumps(request.output_schema)
        first = fixed + json.dumps(request.messages[0], ensure_ascii=False)
        whole = first + json.dumps(request.messages[1:], ensure_ascii=False)
        found = next((text for text in (whole, first) if stored and text in seen), "")
        seen |= {first, whole}
        written = tokens_in(whole) - tokens_in(found)
        total += ledger.cost(Attempt(request.model, 0, output_tokens, written, tokens_in(found)))
    return total


def tokens_in(text: str) -> int:
    return len(text) // CHARACTERS_PER_TOKEN


def grade(file: Path, runs: Path) -> None:
    run, grades = read_grades(file, runs)
    names = [run.name, *filter(None, [read_json(run / START)["with"]])]
    found = {}
    for name in names:
        calls = read_lines(runs / name / CALLS)
        calls.sort(key=lambda call: (call["moment"], call["repeat"]))
        of_run = {id_: g for (of, id_), g in grades.items() if of == name}
        found[name] = (calls, of_run, unusable_before(runs / name, calls))
    write_whole(run / REPORT, report(found))
    for name, of_name in found.items():
        print(f"{name}\n{table(*of_name)}\n")
    print(f"The report, with each failure and its reply, is in {run / REPORT}.")


def moment_ids(text: str) -> list[str]:
    return sorted(set(text.split(",")))


async def main(arguments: list[str], ai: Ai, clock: Clock, folder: Path) -> None:
    parser = argparse.ArgumentParser(prog="tutor_set", description=__doc__)
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("export")
    for name in ("estimate", "run"):
        action = actions.add_parser(name)
        action.add_argument("--repeats", type=int, choices=range(1, 6), default=2)
        action.add_argument("--only", type=moment_ids)
        # A model with no price would count at the highest prices.
        action.add_argument("--model", choices=list(ledger.PRICES))
        action.add_argument("--effort", choices=get_args(Effort))
    actions.choices["estimate"].add_argument("--output-tokens", type=tokens)
    actions.choices["run"].add_argument("--ceiling", type=dollars, required=True)
    actions.choices["run"].add_argument("--with", dest="other")
    go_on_with = actions.add_parser("continue")
    go_on_with.add_argument("--ceiling", type=dollars)
    go_on_with.add_argument("--keep-turned-down", action="store_true")
    actions.add_parser("grade").add_argument("file", type=Path)
    given = parser.parse_args(arguments)

    tutor_set = paid_set(folder)
    if given.action == "export":
        url = make_url(LOCAL_DATABASE_URL).set(database=COPY_DATABASE)
        database = Database(url.render_as_string(hide_password=False))
        try:
            await export(database, folder)
        finally:
            await database.close()
    elif given.action == "grade":
        grade(given.file, tutor_set.runs)
    elif given.action == "continue":
        with only_command(tutor_set.runs):
            keep = given.keep_turned_down
            await go_on(tutor_set, ai, given.ceiling, keep_turned_down=keep)
    else:
        asked = {name: getattr(given, name) for name in ("repeats", "only", "model", "effort")}
        if unknown := set(given.only or []) - {moment.id for moment in load(folder)}:
            sys.exit(f"The set has no moment {', '.join(sorted(unknown))}.")
        if given.action == "estimate":
            show_estimate(folder, asked, given.output_tokens)
            return
        if given.other:
            check_other(tutor_set, given.other, asked)
        with only_command(tutor_set.runs):
            paid = partial(paid_already, tutor_set.runs)
            options = asked | {"with": given.other}
            await start(tutor_set, ai, clock, options, given.ceiling, paid)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:], AnthropicAi(), SystemClock(), SET_FOLDER))
