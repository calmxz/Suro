"""The same request arrives again after the claim of the first one, and before its reply runs."""

import asyncio
import uuid
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from suro.database import Database
from suro.gap import open_try
from suro.outside import AiReply
from suro.teaching import teaching
from tests.assessment_support import (
    CHECK,
    START_ASSESSMENT,
    assessed,
    quizzed_all,
    write_asked,
)
from tests.gap_support import (
    ASK,
    EXPLAIN,
    GAP_ANSWERS,
    SIDE,
    at_try_question,
    in_work,
    side_reply,
    tried,
)
from tests.quiz_support import view
from tests.refusal_support import AGAIN, concept_of, taught_but_c1
from tests.support import FixedClock, ScriptedAi, Streamed, in_pieces
from tests.teaching_support import MESSAGES, START, events, rated, ready_material, said, started

# The path and the body of a request that brings a reply.
type Asked = tuple[str, dict[str, Any] | None]


async def a_start(client: httpx.AsyncClient, ai: ScriptedAi, _: FixedClock) -> Asked:
    material_id = await ready_material(client, ai)
    ai.scripts["tutor"] = [said()]
    return START.format(material_id), None


async def a_message(client: httpx.AsyncClient, ai: ScriptedAi, _: FixedClock) -> Asked:
    material_id = await started(client, ai)
    ai.scripts["tutor_rating"] = rated("weak")
    return MESSAGES.format(material_id), {"text": "Energy."}


async def an_explanation(client: httpx.AsyncClient, ai: ScriptedAi, _: FixedClock) -> Asked:
    material_id = await in_work(client, ai)
    ai.scripts["tutor"] = [tried()]
    concept_id = (await view(client, material_id))["gap"]["concept_id"]
    return EXPLAIN.format(material_id), {"concept_id": concept_id, "text": "Why food?"}


async def a_side_question(client: httpx.AsyncClient, ai: ScriptedAi, _: FixedClock) -> Asked:
    material_id = await at_try_question(client, ai)
    ai.scripts["tutor"] = [side_reply()]
    question_id = (await view(client, material_id))["gap"]["question_id"]
    return ASK.format(material_id), {"question_id": question_id, "text": SIDE}


async def try_again(client: httpx.AsyncClient, ai: ScriptedAi, _: FixedClock) -> Asked:
    material_id = await taught_but_c1(client, ai)
    ai.scripts["tutor"] = [said("Here is C1.")]
    concept_id = concept_of(await view(client, material_id), "C1")["id"]
    return AGAIN.format(material_id), {"concept_id": concept_id}


async def an_assessment(client: httpx.AsyncClient, ai: ScriptedAi, _: FixedClock) -> Asked:
    return START_ASSESSMENT.format(await quizzed_all(client, ai)), None


async def a_new_check(client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock) -> Asked:
    material_id = await quizzed_all(client, ai)
    shown = await assessed(client, ai, clock, material_id)
    ai.scripts["question_writer"] = [write_asked]
    return CHECK.format(material_id), {"concept_id": concept_of(shown, "C1")["id"]}


# Each request that brings a reply, and the AI calls of that reply.
type Prepare = Callable[[httpx.AsyncClient, ScriptedAi, FixedClock], Awaitable[Asked]]
ROUTES: dict[str, tuple[Prepare, list[str]]] = {
    "start": (a_start, ["tutor"]),
    "message": (a_message, ["tutor_rating", "tutor_move"]),
    "explanation": (an_explanation, ["tutor"]),
    "side question": (a_side_question, ["tutor"]),
    "try again": (try_again, ["tutor"]),
    "assessment": (an_assessment, ["question_writer"]),
    "new check": (a_new_check, ["question_writer"]),
}


def slowly(reply: AiReply) -> Streamed:
    """The reply still runs when the second request goes on."""
    return Streamed(in_pieces(reply.text()), reply, pause=0.2)


class Gap:
    """Holds the first transaction that ends from now on, just before or after its commit."""

    def __init__(self, database: Database, *, fails: bool = False) -> None:
        self.reached = asyncio.Event()
        self.over = asyncio.Event()
        real = database.transaction

        @asynccontextmanager
        async def transaction(*, snapshot: bool = False) -> AsyncGenerator[AsyncSession]:
            is_first = False
            async with real(snapshot=snapshot) as db:
                yield db
                if not self.reached.is_set() and fails:
                    self.reached.set()
                    await self.over.wait()
                    raise OSError("The connection dropped before the commit.")
                is_first = not self.reached.is_set()
                self.reached.set()
            if is_first:
                await self.over.wait()

        self.transaction = transaction


async def in_the_gap(
    gap: Gap, first: Awaitable[httpx.Response], second: Awaitable[httpx.Response]
) -> list[Any]:
    """Sends the second request while the first one is held."""
    requests = [asyncio.ensure_future(first)]
    async with asyncio.timeout(5):
        await gap.reached.wait()
        requests.append(asyncio.ensure_future(second))
        # The second request has the time to be refused.
        await asyncio.wait(requests[1:], timeout=0.3)
        gap.over.set()
        return await asyncio.gather(*requests, return_exceptions=True)


@pytest.mark.parametrize(("prepare", "calls"), ROUTES.values(), ids=ROUTES.keys())
async def test_a_repeat_before_the_reply_runs_gets_that_reply_and_is_paid_once(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    clock: FixedClock,
    monkeypatch: pytest.MonkeyPatch,
    prepare: Prepare,
    calls: list[str],
) -> None:
    path, body = await prepare(client, ai, clock)
    headers = {"Message-Id": str(uuid.uuid4())}
    asked = len(ai.requests)
    gap = Gap(empty_database)
    monkeypatch.setattr(empty_database, "transaction", gap.transaction)

    first, second = await in_the_gap(
        gap,
        client.post(path, json=body, headers=headers),
        client.post(path, json=body, headers=headers),
    )

    assert (first.status_code, second.status_code) == (200, 200), second.text
    assert events(first)[-1]["type"] == "replied"
    assert events(second)[-1] == events(first)[-1]
    assert [job for job in ai.jobs()[asked:] if job != "doubt_check"] == calls


@pytest.mark.parametrize(("prepare", "calls"), ROUTES.values(), ids=ROUTES.keys())
async def test_a_repeat_runs_by_itself_when_the_claim_of_the_first_request_fails(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    clock: FixedClock,
    monkeypatch: pytest.MonkeyPatch,
    prepare: Prepare,
    calls: list[str],
) -> None:
    path, body = await prepare(client, ai, clock)
    headers = {"Message-Id": str(uuid.uuid4())}
    asked = len(ai.requests)
    gap = Gap(empty_database, fails=True)
    monkeypatch.setattr(empty_database, "transaction", gap.transaction)

    first, second = await in_the_gap(
        gap,
        client.post(path, json=body, headers=headers),
        client.post(path, json=body, headers=headers),
    )

    assert isinstance(first, OSError)
    assert events(second)[-1]["type"] == "replied"
    assert [job for job in ai.jobs()[asked:] if job != "doubt_check"] == calls


async def test_another_message_before_the_reply_runs_is_still_refused(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    clock: FixedClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path, body = await a_message(client, ai, clock)
    ai.scripts["tutor_move"] = [slowly(said())]
    gap = Gap(empty_database)
    monkeypatch.setattr(empty_database, "transaction", gap.transaction)

    first, second = await in_the_gap(
        gap,
        client.post(path, json=body, headers={"Message-Id": str(uuid.uuid4())}),
        client.post(path, json={"text": "Food."}, headers={"Message-Id": str(uuid.uuid4())}),
    )

    assert events(first)[-1]["type"] == "replied"
    # It is refused, or it comes after the end of the first reply, which the held AI prevents here.
    assert (second.status_code, second.json()["detail"]) == (409, teaching.BUSY)


async def test_an_answer_of_the_try_before_the_side_reply_runs_loses_no_paid_reply(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    clock: FixedClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path, body = await a_side_question(client, ai, clock)
    assert body is not None
    ai.scripts["tutor"] = [slowly(side_reply())]
    answers = GAP_ANSWERS.format(path.split("/")[3])
    gap = Gap(empty_database)
    monkeypatch.setattr(empty_database, "transaction", gap.transaction)

    side, answered = await in_the_gap(
        gap, client.post(path, json=body), client.post(answers, json=body | {"text": "Less."})
    )

    assert (answered.status_code, answered.json()["detail"]) == (409, open_try.STILL_REPLYING)
    assert events(side)[-1]["type"] == "replied"


async def test_repeats_that_wait_for_a_claim_hold_no_connection(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    clock: FixedClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path, body = await a_message(client, ai, clock)
    headers = {"Message-Id": str(uuid.uuid4())}
    gap = Gap(empty_database)
    monkeypatch.setattr(empty_database, "transaction", gap.transaction)
    # As many repeats as the database has connections.
    sent = [asyncio.ensure_future(client.post(path, json=body, headers=headers)) for _ in range(6)]
    async with asyncio.timeout(5):
        await gap.reached.wait()
        await asyncio.sleep(0.3)

        shown = await view(client, int(path.split("/")[3]))
        gap.over.set()
        replies = await asyncio.gather(*sent)

    assert shown["state"] == "teaching"
    assert [events(reply)[-1]["type"] for reply in replies] == ["replied"] * 6


async def test_a_repeat_that_stops_waiting_leaves_the_others_their_reply(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    clock: FixedClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path, body = await a_message(client, ai, clock)
    headers = {"Message-Id": str(uuid.uuid4())}
    asked = len(ai.requests)
    gap = Gap(empty_database)
    monkeypatch.setattr(empty_database, "transaction", gap.transaction)
    sent = [asyncio.ensure_future(client.post(path, json=body, headers=headers)) for _ in range(3)]
    async with asyncio.timeout(5):
        await gap.reached.wait()
        await asyncio.sleep(0.2)
        sent[1].cancel()
        await asyncio.wait([sent[1]])
        gap.over.set()
        replies = await asyncio.gather(sent[0], sent[2])

    assert [events(reply)[-1]["type"] for reply in replies] == ["replied"] * 2
    assert ai.jobs()[asked:] == ["tutor_rating", "tutor_move"]


async def test_an_answer_of_a_try_is_taken_while_a_reply_on_another_material_starts(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    material_id = await at_try_question(client, ai)
    question_id = (await view(client, material_id))["gap"]["question_id"]
    other = await ready_material(client, ai)
    ai.scripts["tutor"] = [slowly(said())]
    gap = Gap(empty_database)
    monkeypatch.setattr(empty_database, "transaction", gap.transaction)

    start, answered = await in_the_gap(
        gap,
        client.post(START.format(other)),
        client.post(
            GAP_ANSWERS.format(material_id), json={"question_id": question_id, "text": "Less."}
        ),
    )

    assert events(start)[-1]["type"] == "replied"
    assert answered.status_code == 200, answered.text
