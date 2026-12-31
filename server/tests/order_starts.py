"""The sessions where an order of requests starts, and the run of an order from one of them."""

import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any

from sqlalchemy import Table, insert, select

from suro.models import Base
from suro.outside import OutsideServices
from suro.outside.storage import LocalStorage
from suro.tutor.tutor_queries import conversation_of
from tests.gap_support import explain, work
from tests.order_support import Ask, At, CountingDatabase, Order, OrderedAi, Run, Try
from tests.quiz_support import answer, settled, view
from tests.support import (
    app_tasks,
    app_tasks_ended,
    deletion_of_all_rows,
    empty,
    give_text,
    open_client,
)

# The state of the teaching at each start.
STATES: dict[At, str | None] = {
    "new": None,
    "teaching": "teaching",
    "offer": "offer_open",
    "ended": "ended",
    "new try": "gap_question",
}


@dataclass(frozen=True)
class Start:
    """A session where an order can start: its rows, and the requests that made them."""

    material_id: int
    question_id: int
    tries: list[Try]
    views: list[list[dict[str, str]]]
    confirmed: dict[str, str | None]
    doubt_checks: int
    rows: list[tuple[Table, list[dict[str, Any]]]]
    # The clock of an order goes on from here.
    time: datetime


@asynccontextmanager
async def opened(
    order: Order, database: CountingDatabase, storage: LocalStorage
) -> AsyncGenerator[Run]:
    ai = OrderedAi(order)
    run = Run(order, database, ai)
    outside = OutsideServices(ai=ai, clock=run.clock, storage=storage, ocr=None)
    async with open_client(database, outside) as run.client:
        try:
            yield run
        finally:
            # A failed order must leave no task that saves into the next one.
            left = [t for t in (*run.requests, *app_tasks()) if not t.done()]
            for task in left:
                # Not a wait for its end: a task that never ends would hide the failure.
                task.cancel()
            await asyncio.gather(*left, return_exceptions=True)


async def reach_a_new_try(run: Run) -> None:
    """Answers the quiz, and works on the concept that it leaves open until its new question."""
    shown = await view(run.client, run.material_id)
    while shown["quiz"]["question"] is not None:
        await answer(run.client, run.material_id, "My answer.", shown)
        shown = await settled(run.client, run.material_id)
    await work(run.client, run.material_id, "Concept C1")
    run.ai.asks_new_try = True
    [*_, replied] = await explain(run.client, run.material_id, None)
    run.question_id = replied["teaching"]["gap"]["question_id"]


class Orders:
    """Runs orders on a database that no other test uses meanwhile."""

    def __init__(self, database: CountingDatabase, storage: LocalStorage) -> None:
        self.database = database
        self.storage = storage
        self.starts: dict[At, Start] = {}

    async def make_starts(self) -> None:
        """Makes each start once, because the requests to get there take longer than most orders."""
        asks: dict[At, tuple[Ask, ...]] = {
            "new": (),
            "teaching": ("start",),
            "offer": ("message", "message"),
            "ended": ("go on learning", "message"),
            "new try": ("start the quiz",),
        }
        self.database.slow_claim = False
        await empty(self.database)
        async with opened(Order("new", ()), self.database, self.storage) as run:
            run.material_id = await give_text(run.client)
            for at, more in asks.items():
                for ask in more:
                    run.ask(ask)
                    await run.requests[-1]
                if at == "new try":
                    await reach_a_new_try(run)
                await app_tasks_ended()
                async with self.database.transaction() as db:
                    conversation = await conversation_of(db, run.material_id)
                    state = None if conversation is None else conversation.state
                    if state != STATES[at]:
                        raise RuntimeError(f"The start {at!r} has the state {state!r}.")
                    rows = [
                        (table, [dict(row) for row in (await db.execute(select(table))).mappings()])
                        for table in Base.metadata.sorted_tables
                    ]
                self.starts[at] = Start(
                    run.material_id,
                    run.question_id,
                    # Their moments are of this run, and an order counts its own.
                    [replace(t, sent=-1, answered=-1) for t in run.tries],
                    list(run.views),
                    dict(run.confirmed),
                    run.ai.jobs().count("doubt_check"),
                    rows,
                    run.clock.time,
                )

    async def run(self, order: Order) -> Run:
        """Runs the order from its start. It raises RuleBroken when a rule does not hold."""
        start = self.starts[order.at]
        async with self.database.transaction() as db:
            await db.execute(deletion_of_all_rows())
            for table, rows in start.rows:
                if rows:
                    await db.execute(insert(table), rows)
        self.database.slow_claim = order.slow_claim
        async with opened(order, self.database, self.storage) as run:
            run.material_id, run.tries = start.material_id, list(start.tries)
            run.question_id = start.question_id
            run.views, run.confirmed = list(start.views), dict(start.confirmed)
            run.earlier_checks, run.clock.time = start.doubt_checks, start.time
            await run.run()
        return run
