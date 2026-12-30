"""Random orders of requests of the teaching, some of them at the same moment.

Run it by hand: see docs/development.md. Its name keeps it out of the other tests. Each part
looks for ORDERS_SECONDS seconds, and the parts run at the same time on 4 workers or more. A failure prints the shortest order that it found, and the command that repeats it.
"""

import os
import time
from collections.abc import AsyncIterator, Iterator
from dataclasses import replace
from typing import get_args

import pytest
from hypothesis import Phase, given, settings
from hypothesis import strategies as st

from suro import saving
from suro.outside.storage import LocalStorage
from tests.conftest import TEST_DATABASE
from tests.order_support import (
    Ask,
    At,
    CountingDatabase,
    End,
    Move,
    Order,
    Orders,
)
from tests.support import prepare_test_database

SECONDS = float(os.environ.get("ORDERS_SECONDS", "60"))
# The most time to cut a failing order down.
SHRINK_SECONDS = 60
# The order that a failure printed.
AGAIN = os.environ.get("ORDERS_AGAIN")
TRIES_AGAIN = 50
# An order that never ends takes long to fail, so the tries also stop after this time.
SECONDS_AGAIN = 60

# Most requests are a message or a repeat. A deletion ends what the order can still find.
asks = st.sampled_from([*["message"] * 6, *["repeat"] * 2, *get_args(Ask)])
moves = st.builds(
    Move,
    when=st.sampled_from(["after", "during", 0, 1, 2, 3, 4]),
    asks=st.lists(asks, min_size=1, max_size=3).map(tuple),
)


def with_a_start(order: Order) -> Order:
    """Before the teaching starts, Suro refuses everything but a start and a deletion."""
    if order.at != "new":
        return order
    first, *later = order.moves
    return replace(order, moves=(Move(first.when, ("start", *first.asks)), *later))


orders = st.builds(
    Order,
    at=st.sampled_from(get_args(At)),
    moves=st.lists(moves, min_size=1, max_size=8).map(tuple),
    ends=st.lists(st.sampled_from(get_args(End)), max_size=6).map(tuple),
    slow_check=st.booleans(),
).map(with_a_start)


@pytest.fixture(scope="module")
async def runner(
    anyio_backend: str, tmp_path_factory: pytest.TempPathFactory
) -> AsyncIterator[Orders]:
    database = CountingDatabase(await prepare_test_database(TEST_DATABASE))
    runner = Orders(database, LocalStorage(tmp_path_factory.mktemp("materials")))
    await runner.make_starts()
    yield runner
    await database.close()


@pytest.fixture(scope="module", autouse=True)
def fast_retries() -> Iterator[None]:
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(saving, "RETRY_WAITS", (0, 0, 0))
        yield


class Search:
    """The time and the count of one part."""

    def __init__(self) -> None:
        self.start = time.monotonic()
        self.failed_at: float | None = None
        self.orders = 0
        self.orders_to_failure: int | None = None
        self.last_failed: Order | None = None

    def is_over(self) -> bool:
        if self.failed_at is None:
            return time.monotonic() > self.start + SECONDS
        return time.monotonic() > self.failed_at + SHRINK_SECONDS


@pytest.fixture(scope="module", params=[1, 2, 3, 4], ids="part {}".format)
def search() -> Iterator[Search]:
    search = Search()
    yield search
    seconds = time.monotonic() - search.start
    print(f"{search.orders} orders in {seconds:.0f} s, first failure: {search.orders_to_failure}")


# Before the search, because pytest shows the count of the last part only with a test that ran.
@pytest.mark.skipif(AGAIN is None, reason="Only with ORDERS_AGAIN")
async def test_the_given_order_keeps_the_rules(runner: Orders) -> None:
    order = eval(str(AGAIN), {"Order": Order, "Move": Move})
    failures: list[Exception] = []
    start, tries = time.monotonic(), 0
    while tries < TRIES_AGAIN and time.monotonic() < start + SECONDS_AGAIN:
        tries += 1
        try:
            await runner.run(order)
        except Exception as error:  # noqa: BLE001 -- It is raised below.
            failures.append(error)
    count = f"The order fails in {len(failures)} of {tries} tries."
    print(count)
    if failures:
        failures[0].add_note(count)
        raise failures[0]


@pytest.mark.skipif(AGAIN is not None, reason="ORDERS_AGAIN repeats one order")
# CI would turn the random orders off with its own profile of Hypothesis.
@settings(
    # More than fit in the time.
    max_examples=max(1, int(SECONDS * 50)),
    deadline=None,
    database=None,
    derandomize=False,
    report_multiple_bugs=False,
    phases=[Phase.generate, Phase.shrink],
)
@given(order=orders)
async def test_random_orders_of_requests_keep_the_rules(
    runner: Orders, search: Search, order: Order
) -> None:
    # After its time, each order passes at once, but for the one that Hypothesis reports.
    if search.is_over() and order != search.last_failed:
        return
    search.orders += 1
    try:
        await runner.run(order)
    except Exception as error:
        search.last_failed = order
        if search.failed_at is None:
            search.failed_at, search.orders_to_failure = time.monotonic(), search.orders
        # Double quotes, so that the command works in a shell.
        again = repr(order).replace("'", '"')
        error.add_note(
            f"This order fails:\n{again}\n"
            "Two requests at once do not always meet in the same way. To see how often it fails, "
            f"run this in server/:\nORDERS_AGAIN='{again}' uv run pytest "
            "tests/teaching/random_orders.py -n 0 -rP --show-capture=stdout"
        )
        raise
