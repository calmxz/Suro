"""The random orders notice an app that is broken on purpose: see order_support."""

import asyncio
from collections.abc import AsyncIterator
from typing import Any, Literal

import pytest
from sqlalchemy import delete, update

from suro import saving
from suro.doubt import doubting
from suro.models import DoubtCheck, TutorTurn
from suro.outside.storage import LocalStorage
from suro.teaching import teaching_reply
from suro.tutor.tutor_reply import TutorReplies
from tests import order_support
from tests.conftest import TEST_DATABASE
from tests.order_starts import Orders
from tests.order_support import CountingDatabase, Move, Order, RuleBroken
from tests.support import prepare_test_database

pytestmark = pytest.mark.database

MESSAGE = Move("after", ("message",))
REPEAT = Order("teaching", (MESSAGE, Move("after", ("repeat",))))
ONE_MESSAGE = [
    Order("new", (Move("after", ("start",)), MESSAGE)),
    Order("teaching", (MESSAGE,)),
    Order("offer", (MESSAGE,)),
    Order("ended", (MESSAGE,)),
]
# The repeat arrives while Suro asks the AI.
DURING = [
    Order("teaching", (MESSAGE, Move("during", ("repeat",)))),
    Order("new try", (Move("after", ("side question",)), Move("during", ("repeat",)))),
]
# The repeat arrives after the claim of the step, and before the reply runs.
BEFORE_THE_REPLY = [
    Order("new", (Move("after", ("start", "repeat")),), slow_claim=True),
    Order("teaching", (Move("after", ("message", "repeat")),), slow_claim=True),
    Order("new try", (Move("after", ("side question", "repeat")),), slow_claim=True),
]
# Suro refuses one more request for another reason, or some requests came before the order.
WITH_OTHERS = [
    Order("teaching", (Move("after", ("message", "repeat", "start")),), slow_claim=True),
    Order("offer", (Move("after", ("message", "repeat", "repeat")),), slow_claim=True),
]
# Another message has the step.
OTHER_MESSAGE = Order("teaching", (MESSAGE, Move("during", ("message", "repeat"))))


class NoLock(asyncio.Lock):
    """Lets each request in at once."""

    async def acquire(self) -> Literal[True]:
        return True

    def release(self) -> None:
        pass


def name(order: Order) -> str:
    return order.at


@pytest.fixture(scope="module")
async def orders(
    anyio_backend: str, tmp_path_factory: pytest.TempPathFactory
) -> AsyncIterator[Orders]:
    database = CountingDatabase(await prepare_test_database(TEST_DATABASE))
    orders = Orders(database, LocalStorage(tmp_path_factory.mktemp("materials")))
    await orders.make_starts()
    yield orders
    await database.close()


@pytest.fixture(autouse=True)
def fast_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(saving, "RETRY_WAITS", (0, 0, 0))


@pytest.mark.parametrize(
    "order",
    [REPEAT, *ONE_MESSAGE, *DURING, *BEFORE_THE_REPLY, *WITH_OTHERS, OTHER_MESSAGE],
    ids=name,
)
async def test_the_orders_keep_the_rules_on_the_unbroken_app(orders: Orders, order: Order) -> None:
    await orders.run(order)


async def test_a_reply_with_no_event_breaks_a_rule(
    orders: Orders, monkeypatch: pytest.MonkeyPatch
) -> None:
    earlier = TutorReplies.earlier

    async def loses_the_event(self: TutorReplies, *args: Any) -> Any:
        events = await earlier(self, *args)
        if events is not None:
            events.get_nowait()
        return events

    monkeypatch.setattr(TutorReplies, "earlier", loses_the_event)

    with pytest.raises(RuleBroken, match="Rule 4: The request 'repeat'"):
        await orders.run(REPEAT)


@pytest.mark.parametrize("order", DURING, ids=name)
async def test_a_repeat_that_misses_the_reply_that_runs_breaks_a_rule(
    orders: Orders, order: Order, monkeypatch: pytest.MonkeyPatch
) -> None:
    earlier = TutorReplies.earlier

    async def misses_the_reply(self: TutorReplies, *args: Any) -> Any:
        events = await earlier(self, *args)
        # A saved reply has its event already.
        return None if events is not None and events.empty() else events

    monkeypatch.setattr(TutorReplies, "earlier", misses_the_reply)

    with pytest.raises(RuleBroken, match="Rule 6: Suro was busy"):
        await orders.run(order)


@pytest.mark.parametrize("order", [*BEFORE_THE_REPLY, *WITH_OTHERS], ids=name)
async def test_a_repeat_between_the_claim_and_the_reply_breaks_a_rule_with_no_lock(
    orders: Orders, order: Order, monkeypatch: pytest.MonkeyPatch
) -> None:
    init = TutorReplies.__init__

    def has_no_lock(self: TutorReplies, *args: Any) -> None:
        init(self, *args)
        # Not `asyncio.Lock` itself: the connections that open meanwhile would lose theirs too.
        monkeypatch.setattr(self, "_claiming", NoLock())

    monkeypatch.setattr(TutorReplies, "__init__", has_no_lock)
    # Seconds. A repeat that has to open its connection first can need more than the usual time.
    monkeypatch.setattr(order_support, "SLOW_CLAIM", 0.3)

    with pytest.raises(RuleBroken, match="Rule 6: Suro was busy"):
        await orders.run(order)


@pytest.mark.parametrize("order", ONE_MESSAGE, ids=name)
async def test_a_second_check_of_an_objective_breaks_a_rule(
    orders: Orders, order: Order, monkeypatch: pytest.MonkeyPatch
) -> None:
    answer = teaching_reply._answer

    async def checks_again(replies: TutorReplies, claim: Any, *args: Any) -> Any:
        async with replies.database.transaction() as db:
            conversation = await teaching_reply.conversation_of(db, claim.material_id)
            assert conversation is not None
            await db.execute(delete(DoubtCheck))
        ids = (claim.learner_id, claim.material_id, conversation.objective_id)
        replies.checks.start(doubting.PagesToCheck(*ids, "file", "", [1]))
        return await answer(replies, claim, *args)

    monkeypatch.setattr(teaching_reply, "_answer", checks_again)

    with pytest.raises(RuleBroken, match="Rule 1: Suro checked the same objective twice"):
        await orders.run(order)


@pytest.mark.parametrize("order", ONE_MESSAGE, ids=name)
async def test_a_change_of_an_earlier_tutor_turn_breaks_a_rule(
    orders: Orders, order: Order, monkeypatch: pytest.MonkeyPatch
) -> None:
    save_reply = TutorReplies.save_reply

    async def changes_the_first_reply(
        self: TutorReplies, claim: Any, conversation_id: int, history: Any, *args: Any
    ) -> Any:
        replied = await save_reply(self, claim, conversation_id, history, *args)
        if history.position > 0:
            async with self.database.transaction() as db:
                first = (TutorTurn.conversation_id == conversation_id, TutorTurn.position == 1)
                await db.execute(update(TutorTurn).where(*first).values(shown="Other words."))
        return replied

    monkeypatch.setattr(TutorReplies, "save_reply", changes_the_first_reply)

    with pytest.raises(RuleBroken, match="Rule 2: Suro showed these turns"):
        await orders.run(order)


async def test_a_start_that_does_not_reach_its_state_fails(
    orders: Orders, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(teaching_reply, "STRONG_IN_ROW", 3)

    with pytest.raises(RuntimeError, match="The start 'offer' has the state 'teaching'"):
        await Orders(orders.database, orders.storage).make_starts()
