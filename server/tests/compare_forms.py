"""Asks both forms of the tutor about the same practice answers, for the comparison of #114.

It reads a conversation whose practice question is open, and makes the calls of each form for
each answer, with the code of the routes. It saves no turn, so both forms answer from the same
pages, the same history, and the same question. Every call is paid, and writes its ledger line.
It claims no step and checks no spending limit, so send nothing else to the material while it runs.

Run it in server/: uv run --env-file ../.env python -m tests.compare_forms <material id> <file>
The file is JSON: a list of {"kind": "strong" | "wrong" | "between", "text": "..."}.
It adds one line for each answer and form to suro-paid-114/results.jsonl in the temporary folder
of the system.
"""

import asyncio
import json
import sys
import tempfile
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any, Literal

from sqlalchemy import func, select

from suro.database import Database
from suro.models import Concept, LedgerLine, Material, TutorTurn
from suro.outside import OutsideServices, SystemClock
from suro.outside.anthropic import AnthropicAi
from suro.outside.storage import LocalStorage
from suro.settings import database_url, material_folder
from suro.tutor import TutorForm
from suro.tutor_events import TurnFailed
from suro.tutor_queries import conversation_of
from suro.tutor_reply import Claim, TutorReplies, history_of

# Outside the repo: the results hold the words of a material.
RESULTS = Path(tempfile.gettempdir()) / "suro-paid-114" / "results.jsonl"


@dataclass(frozen=True)
class Answer:
    # What the answer is written to be.
    kind: Literal["strong", "wrong", "between"]
    text: str


def add_time(times: list[float], _: object) -> None:
    times.append(time.monotonic())


async def compare(
    database: Database, outside: OutsideServices, material_id: int, answers: list[Answer]
) -> AsyncIterator[dict[str, Any]]:
    """One result for each answer and each form, as soon as its calls end."""
    async with database.transaction() as db:
        material = await db.get_one(Material, material_id)
        conversation = await conversation_of(db, material_id)
        if conversation is None or conversation.state != "teaching":
            raise SystemExit("The material has no conversation in the state 'teaching'.")
        if conversation.two_calls or conversation.advisor:
            raise SystemExit("The conversation must be of the one-call form, with no advisor.")
        if not conversation.practice_open:
            raise SystemExit("The conversation has no open practice question.")
        history = await history_of(db, conversation.id)
        names = (
            await db.scalars(
                select(Concept.name)
                .where(Concept.objective_id == conversation.objective_id)
                .order_by(Concept.position)
            )
        ).all()
        question = await db.scalar(
            select(TutorTurn.shown)
            .where(TutorTurn.conversation_id == conversation.id)
            .order_by(TutorTurn.position.desc())
            .limit(1)
        )
    replies = TutorReplies(database, outside, TutorForm())
    claim = Claim(material.learner_id, material_id, outside.clock.now())
    forms = [("one_call", False), ("two_calls", True)]
    for number, answer in enumerate(answers):
        # Each form goes first for half of the answers. The first call after a pause of five
        # minutes pays for a new stored copy.
        for form, two_calls in forms if number % 2 == 0 else reversed(forms):
            result: dict[str, Any] = {
                "at": outside.clock.now().isoformat(),
                "material_id": material_id,
                "concept": names[conversation.concept_position],
                "question": question,
                "kind": answer.kind,
                "answer": answer.text,
                "form": form,
            }
            async with database.transaction() as db:
                before = await db.scalar(select(func.max(LedgerLine.id))) or 0
            sent = time.monotonic()
            text_times: list[float] = []
            try:
                _, rating, fields, _ = await replies.exchange(
                    claim,
                    conversation,
                    history,
                    names,
                    answer.text,
                    partial(add_time, text_times),
                    two_calls=two_calls,
                )
                result |= {
                    "rating": rating,
                    "message": fields.message,
                    "asks_practice_question": fields.asks_practice_question,
                }
            except TurnFailed as failed:
                result["failed"] = failed.failure
            except Exception as error:  # noqa: BLE001
                # The call can be paid already, so its line of the results stays.
                result["failed"] = type(error).__name__
            result["seconds"] = round(time.monotonic() - sent, 1)
            result["first_text_seconds"] = round(text_times[0] - sent, 1) if text_times else None
            async with database.transaction() as db:
                lines = (
                    await db.scalars(
                        select(LedgerLine)
                        .where(LedgerLine.id > before, LedgerLine.material_id == material_id)
                        .order_by(LedgerLine.id)
                    )
                ).all()
            result |= {
                "jobs": [line.job for line in lines],
                "stop_reasons": [line.stop_reason for line in lines],
                "refusal_categories": [line.refusal_category for line in lines],
                "input_tokens": sum(line.input_tokens for line in lines),
                "output_tokens": sum(line.output_tokens for line in lines),
                "cache_write_tokens": sum(line.cache_write_tokens for line in lines),
                "cache_read_tokens": sum(line.cache_read_tokens for line in lines),
                "cost": float(sum(line.cost for line in lines)),
            }
            yield result


async def run(material_id: int, answers: list[Answer]) -> None:
    database = Database(database_url())
    outside = OutsideServices(
        ai=AnthropicAi(), clock=SystemClock(), storage=LocalStorage(material_folder())
    )
    RESULTS.parent.mkdir(exist_ok=True)
    try:
        async for result in compare(database, outside, material_id, answers):
            # At once: a later call can fail, and this one is paid.
            with RESULTS.open("a", encoding="utf-8") as file:
                file.write(json.dumps(result, ensure_ascii=False) + "\n")
            # The JSON form keeps a newline of a model's text inside its quotes.
            print(json.dumps({**result, "question": None}, indent=1))
    finally:
        await database.close()


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    answers = [Answer(**entry) for entry in json.loads(Path(sys.argv[2]).read_text("utf-8"))]
    asyncio.run(run(int(sys.argv[1]), answers))


if __name__ == "__main__":
    main()
