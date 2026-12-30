"""The real AI adapter, on the real SDK stream, with Anthropic replaced by recorded bytes."""

import asyncio
import json
from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx2
import pytest
from anthropic import APIConnectionError, AsyncAnthropic, BadRequestError, InternalServerError
from anthropic.types.beta import BetaMessage
from sqlalchemy import select

from suro.database import Database
from suro.ledger import ask, cost
from suro.models import Learner, LedgerLine
from suro.outside import AiRequest, Attempt, OutsideServices
from suro.outside import anthropic as outside
from suro.outside.anthropic import AnthropicAi, reply_from_message
from suro.outside.storage import LocalStorage
from tests.support import FixedClock, give_text, open_client, spend, split_json, split_request

START = {
    "type": "message_start",
    "message": {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-sonnet-5-5",
        "content": [],
        "stop_reason": None,
        "stop_sequence": None,
        "usage": {
            "input_tokens": 1_000_000,
            "output_tokens": 2,
            "cache_creation_input_tokens": 300,
            "cache_read_input_tokens": 200,
        },
    },
}
TEXT_START = {
    "type": "content_block_start",
    "index": 0,
    "content_block": {"type": "text", "text": ""},
}


def text(chunk: str) -> dict:
    delta = {"type": "text_delta", "text": chunk}
    return {"type": "content_block_delta", "index": 0, "delta": delta}


FULL = [
    START,
    TEXT_START,
    text(split_json()),
    {"type": "content_block_stop", "index": 0},
    {
        "type": "message_delta",
        "delta": {"stop_reason": "end_turn", "stop_sequence": None},
        "usage": {"output_tokens": 900},
    },
    {"type": "message_stop"},
]


def sse(events: list[dict]) -> bytes:
    return b"".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n".encode() for e in events)


def anthropic(
    events: list[dict],
    then: str = "end",
    status: int = 200,
    error: dict | None = None,
    sent: list[httpx2.Request] | None = None,
):
    """A client whose Messages API streams the events, then ends, drops, or hangs.

    Each request goes into `sent`.
    """

    async def body() -> AsyncIterator[bytes]:
        yield sse(events)
        if then == "drop":
            raise httpx2.ReadError("The connection dropped.")
        if then == "hang":
            await asyncio.Event().wait()

    async def handle(request: httpx2.Request) -> httpx2.Response:
        await request.aread()
        if sent is not None:
            sent.append(request)
        if request.url.path == "/v1/files":
            metadata = {
                "id": "file_1",
                "type": "file",
                "filename": "material-1.txt",
                "mime_type": "text/plain",
                "size_bytes": 6,
                "created_at": "2026-01-01T00:00:00Z",
            }
            return httpx2.Response(200, json=metadata)
        if status != 200:
            return httpx2.Response(status, json={"type": "error", "error": error})
        if request.method == "DELETE":
            return httpx2.Response(200, json={"id": "file_1", "type": "file_deleted"})
        headers = {"content-type": "text/event-stream", "request-id": "req_1"}
        return httpx2.Response(200, headers=headers, content=body())

    client = httpx2.AsyncClient(transport=httpx2.MockTransport(handle))
    return AnthropicAi(AsyncAnthropic(api_key="test", http_client=client, max_retries=0))


@pytest.fixture
def short_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(outside, "CALL_TIME_LIMIT", timedelta(seconds=0.2))


async def test_a_whole_stream_gives_the_whole_reply() -> None:
    reply = await anthropic(FULL).send(split_request())

    assert (reply.stop_reason, reply.request_id, reply.output_estimated) == (
        "end_turn",
        "req_1",
        False,
    )
    assert reply.text() == split_json()
    assert reply.attempts == [Attempt("claude-sonnet-5-5", 1_000_000, 900, 300, 200)]


@pytest.mark.parametrize("then", ["drop", "hang"])
@pytest.mark.usefixtures("short_limit")
async def test_a_reply_that_breaks_off_counts_its_input_and_an_estimate_of_its_output(
    then: str,
) -> None:
    reply = await anthropic([START, TEXT_START, text("x" * 3001)], then).send(split_request())

    assert (reply.stop_reason, reply.output_estimated) == ("suro:broken_off", True)
    # 3,001 characters at one token for 3 characters, rounded up.
    assert reply.attempts == [Attempt("claude-sonnet-5-5", 1_000_000, 1001, 300, 200)]


async def test_a_request_with_a_limit_of_its_own_ends_at_that_limit() -> None:
    # CALL_TIME_LIMIT stays at 20 minutes, so only the limit of the request can end the call.
    request = replace(split_request(), time_limit=timedelta(seconds=0.2))

    async with asyncio.timeout(5):
        reply = await anthropic([START, TEXT_START, text("x")], "hang").send(request)

    assert reply.stop_reason == "suro:broken_off"


async def test_an_estimate_is_never_less_than_the_output_that_the_stream_reported() -> None:
    reply = await anthropic([START, TEXT_START, text("x")], "drop").send(split_request())

    assert reply.attempts[0].output_tokens == 2


@pytest.mark.parametrize("then", ["drop", "hang"])
@pytest.mark.usefixtures("short_limit")
async def test_a_call_that_breaks_before_the_reply_starts_raises(then: str) -> None:
    with pytest.raises((APIConnectionError, TimeoutError)):
        await anthropic([], then).send(split_request())


@pytest.mark.parametrize(
    "error",
    [
        {
            "type": "invalid_request_error",
            "message": "The PDFs hold too much text.",
            "details": {"error_code": "document_text_limit_exceeded"},
        },
        {
            "type": "invalid_request_error",
            "message": "prompt is too long: 1200000 tokens > 1000000",
        },
    ],
    ids=["document text limit", "prompt is too long"],
)
async def test_a_material_too_long_for_the_model_gives_our_own_stop_reason(error: dict) -> None:
    reply = await anthropic([], status=400, error=error).send(split_request())

    assert (reply.stop_reason, reply.attempts) == ("suro:too_long", [])


async def test_a_400_for_another_cause_still_raises() -> None:
    error = {"type": "invalid_request_error", "message": "max_tokens: too large for this model"}

    with pytest.raises(BadRequestError):
        await anthropic([], status=400, error=error).send(split_request())


@pytest.mark.parametrize("status", [200, 404])
async def test_a_deletion_ends_when_the_file_is_gone_now_or_was_gone_before(status: int) -> None:
    sent: list[httpx2.Request] = []

    await anthropic([], status=status, sent=sent).delete_file("file_1")

    assert [(request.method, request.url.path) for request in sent] == [
        ("DELETE", "/v1/files/file_1")
    ]


async def test_a_deletion_that_anthropic_refuses_raises() -> None:
    with pytest.raises(InternalServerError):
        await anthropic([], status=500).delete_file("file_1")


async def test_a_reply_that_broke_off_counts_toward_the_owners_budget(
    empty_database: Database, tmp_path: Path
) -> None:
    clock = FixedClock()
    await spend(empty_database, "18.50", clock.now())
    ai = anthropic([START, TEXT_START, text("x" * 300)], "drop")
    services = OutsideServices(ai=ai, clock=clock, storage=LocalStorage(tmp_path))

    async with open_client(empty_database, services) as client:
        shown = await client.get(f"/api/materials/{await give_text(client)}")
        again = await client.post("/api/materials/text", json={"text": "Cells."})

    async with empty_database.transaction() as db:
        line = await db.scalar(select(LedgerLine).where(LedgerLine.material_id.is_not(None)))
    assert line is not None
    assert (line.stop_reason, line.output_estimated, line.output_tokens) == (
        "suro:broken_off",
        True,
        100,
    )
    # 1,000,000 x $2 + 300 x $2.50 + 200 x $0.10 + 100 x $10, for each million.
    assert line.cost == Decimal("2.001770")
    assert shown.json()["state"] == "failed"
    assert again.status_code == 429


def fallback(index: int) -> list[dict]:
    block = {
        "type": "fallback",
        "from": {"model": "claude-sonnet-5-5"},
        "to": {"model": "claude-sonnet-5"},
        "trigger": {"type": "refusal", "category": "cyber"},
    }
    return [
        {"type": "content_block_start", "index": index, "content_block": block},
        {"type": "content_block_stop", "index": index},
    ]


def text_block(index: int, chunk: str) -> list[dict]:
    return [
        {
            "type": "content_block_start",
            "index": index,
            "content_block": {"type": "text", "text": ""},
        },
        {
            "type": "content_block_delta",
            "index": index,
            "delta": {"type": "text_delta", "text": chunk},
        },
        {"type": "content_block_stop", "index": index},
    ]


async def test_a_break_after_a_decline_in_mid_output_counts_each_model_that_ran() -> None:
    events = [START, *text_block(0, "x" * 3000), *fallback(1), *text_block(2, "y" * 600)]

    reply = await anthropic(events, "drop").send(split_request())

    # Each model read the input. Sonnet 5.5 wrote 3,000 characters, and Sonnet 5 wrote 600.
    assert reply.attempts == [
        Attempt("claude-sonnet-5-5", 1_000_000, 1000, 300, 200),
        Attempt("claude-sonnet-5", 1_000_000, 200, 300, 200),
    ]
    # $2.01077 for Sonnet 5.5, and $2.00279 for Sonnet 5.
    assert sum(cost(a) for a in reply.attempts) == Decimal("4.01356")


async def test_a_break_after_a_decline_before_any_output_counts_the_declined_model() -> None:
    # message_start names the fallback model when the decline comes before any output.
    begun = json.loads(json.dumps(START))
    begun["message"]["model"] = "claude-sonnet-5"
    events = [begun, *fallback(0), *text_block(1, "y" * 600)]

    reply = await anthropic(events, "drop").send(split_request())

    assert reply.attempts == [
        Attempt("claude-sonnet-5-5", 1_000_000, 0, 300, 200),
        Attempt("claude-sonnet-5", 1_000_000, 200, 300, 200),
    ]
    # $2.00077 for Sonnet 5.5, and $2.00279 for Sonnet 5.
    assert sum(cost(a) for a in reply.attempts) == Decimal("4.00356")


@pytest.mark.parametrize(
    "events",
    [FULL[:-1], [*FULL[:-2], FULL[-1]]],
    ids=["no message_stop", "no stop reason"],
)
async def test_a_stream_that_ends_before_its_reply_is_finished_is_broken_off(
    events: list[dict],
) -> None:
    reply = await anthropic(events).send(split_request())

    assert reply.stop_reason == "suro:broken_off"


@pytest.mark.parametrize(
    ("events", "line"),
    [
        ([START, TEXT_START, text("x" * 300)], ("suro:broken_off", 1_000_000, 100, True)),
        ([], ("suro:no_reply", 0, 0, False)),
    ],
    ids=["after the reply started", "before the reply started"],
)
async def test_a_cancelled_call_writes_its_ledger_line_and_stays_cancelled(
    empty_database: Database, tmp_path: Path, events: list[dict], line: tuple
) -> None:
    services = OutsideServices(
        ai=anthropic(events, "hang"), clock=FixedClock(), storage=LocalStorage(tmp_path)
    )
    async with empty_database.transaction() as db:
        learner = (await db.scalars(select(Learner))).one()

    call = asyncio.create_task(
        ask(
            empty_database,
            services,
            split_request(),
            learner_id=learner.id,
            material_id=None,
            after_refusal="offered_try_again",
        )
    )
    await asyncio.sleep(0.3)
    call.cancel()
    with pytest.raises(asyncio.CancelledError):
        await call

    async with empty_database.transaction() as db:
        saved = (await db.scalars(select(LedgerLine))).one()
    assert (
        saved.stop_reason,
        saved.input_tokens,
        saved.output_tokens,
        saved.output_estimated,
    ) == line


def tutor_request(**fields: Any) -> AiRequest:
    return replace(split_request(), job="tutor", **fields)


ADVISOR = {"type": "advisor_20260301", "name": "advisor", "model": "claude-opus-5-5"}


async def test_a_streamed_call_gives_each_piece_of_text_as_it_arrives_and_the_whole_reply() -> None:
    events = [START, TEXT_START, text('{"mess'), text('age": "Hi'), *FULL[3:]]
    pieces: list[str] = []

    reply = await anthropic(events).send(split_request(), pieces.append)

    assert pieces == ['{"mess', 'age": "Hi']
    assert (reply.stop_reason, reply.text()) == ("end_turn", '{"message": "Hi')


async def test_a_request_with_the_advisor_sends_the_tool_its_beta_and_the_cache_to_the_end() -> (
    None
):
    sent: list[httpx2.Request] = []

    await anthropic(FULL, sent=sent).send(tutor_request(tools=(ADVISOR,), cache_to_the_end=True))

    body = json.loads(sent[0].content)
    assert body["tools"] == [ADVISOR]
    assert body["cache_control"] == {"type": "ephemeral"}
    assert "advisor-tool-2026-03-01" in sent[0].headers["anthropic-beta"]


async def test_a_request_with_no_tools_sends_no_tools_and_no_cache_to_the_end() -> None:
    sent: list[httpx2.Request] = []

    await anthropic(FULL, sent=sent).send(split_request())

    body = json.loads(sent[0].content)
    assert ("tools" in body, "cache_control" in body) == (False, False)
    assert "advisor" not in sent[0].headers["anthropic-beta"]


# The blocks of a reply as the wire gives them, each with its events.
WIRE_BLOCKS = [
    {"type": "thinking", "thinking": "Plan the answer.", "signature": "c2lnbmF0dXJl"},
    {"type": "server_tool_use", "id": "srvtoolu_1", "name": "advisor", "input": {}},
    {
        "type": "advisor_tool_result",
        "tool_use_id": "srvtoolu_1",
        "content": {"type": "advisor_redacted_result", "encrypted_content": "ZW5j"},
    },
    {
        "type": "fallback",
        "from": {"model": "claude-sonnet-5-5"},
        "to": {"model": "claude-sonnet-5"},
        "trigger": {"type": "refusal", "category": None},
    },
    {"type": "text", "text": '{"message": "Hi"}'},
]


def wire_events(blocks: list[dict]) -> list[dict]:
    events: list[dict] = [START]
    for index, block in enumerate(blocks):
        start = dict(block)
        deltas = []
        if block["type"] == "thinking":
            start |= {"thinking": "", "signature": ""}
            deltas = [
                {"type": "thinking_delta", "thinking": block["thinking"]},
                {"type": "signature_delta", "signature": block["signature"]},
            ]
        elif block["type"] == "text":
            start |= {"text": ""}
            deltas = [{"type": "text_delta", "text": block["text"]}]
        events.append({"type": "content_block_start", "index": index, "content_block": start})
        events += [{"type": "content_block_delta", "index": index, "delta": d} for d in deltas]
        events.append({"type": "content_block_stop", "index": index})
    return [*events, *FULL[-2:]]


async def test_the_blocks_of_a_reply_go_back_to_the_api_as_the_wire_gave_them() -> None:
    sent: list[httpx2.Request] = []
    ai = anthropic(wire_events(WIRE_BLOCKS), sent=sent)
    reply = await ai.send(split_request())

    again = [
        {"role": "user", "content": "Teach me."},
        {"role": "assistant", "content": reply.content},
        {"role": "user", "content": "Go on."},
    ]
    await ai.send(replace(split_request(), messages=again))

    assert json.loads(sent[1].content)["messages"][1]["content"] == WIRE_BLOCKS


def advisor_message() -> BetaMessage:
    return BetaMessage.model_validate(
        {
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": "claude-sonnet-5-5",
            "content": WIRE_BLOCKS[1:3] + WIRE_BLOCKS[4:],
            "stop_reason": "end_turn",
            "stop_details": None,
            "usage": {
                "input_tokens": 3_000,
                "output_tokens": 300,
                "cache_creation_input_tokens": 0,
                "cache_read_input_tokens": 0,
                "iterations": [
                    {
                        "type": "message",
                        "input_tokens": 1_000,
                        "output_tokens": 100,
                        "cache_creation_input_tokens": 0,
                        "cache_read_input_tokens": 0,
                    },
                    {
                        "type": "advisor_message",
                        "model": "claude-opus-5-5",
                        "input_tokens": 1_500,
                        "output_tokens": 1_600,
                        "cache_creation_input_tokens": 0,
                        "cache_read_input_tokens": 0,
                    },
                    {
                        "type": "message",
                        "input_tokens": 2_000,
                        "output_tokens": 200,
                        "cache_creation_input_tokens": 0,
                        "cache_read_input_tokens": 0,
                    },
                ],
            },
        }
    )


def test_the_tokens_of_an_advisor_call_count_at_the_advisors_price() -> None:
    reply = reply_from_message(advisor_message(), model_asked="claude-sonnet-5-5", request_id=None)

    assert reply.attempts == [
        Attempt("claude-sonnet-5-5", 1_000, 100, 0, 0),
        Attempt("claude-opus-5-5", 1_500, 1_600, 0, 0),
        Attempt("claude-sonnet-5-5", 2_000, 200, 0, 0),
    ]
    # Sonnet 5.5: 3,000 x $2 + 300 x $10. Opus 5.5: 1,500 x $4 + 1,600 x $20. For each million.
    assert sum(cost(a) for a in reply.attempts) == Decimal("0.047")


async def test_a_break_after_an_advisor_result_estimates_the_output_after_it() -> None:
    advised = json.loads(advisor_message().to_json())["usage"]["iterations"][:2]
    advised[0] |= {"cache_creation_input_tokens": 50, "cache_read_input_tokens": 400}
    events = wire_events(WIRE_BLOCKS[1:3])
    events.append(
        {
            "type": "message_delta",
            "delta": {"stop_reason": None, "stop_sequence": None},
            "usage": {"output_tokens": 100, "iterations": advised},
        }
    )
    events += text_block(2, "x" * 600)

    reply = await anthropic(events, "drop").send(tutor_request(tools=(ADVISOR,)))

    assert reply.output_estimated
    assert reply.attempts[1:] == [
        Attempt("claude-opus-5-5", 1_500, 1_600, 0, 0),
        # The second pass read the first pass again, and the advice: 1,450 + 100 + 1,600 tokens.
        Attempt("claude-sonnet-5-5", 3_150, 200, 0, 0),
    ]


async def test_a_break_during_an_advisor_call_counts_the_advisor_at_its_cap() -> None:
    capped = ADVISOR | {"max_tokens": 2048}
    events = wire_events(WIRE_BLOCKS[1:2])[:-2]

    reply = await anthropic(events, "drop").send(tutor_request(tools=(capped,)))

    # It read about the whole input: 1,000,000 + 300 + 200 tokens.
    assert reply.attempts[-1] == Attempt("claude-opus-5-5", 1_000_500, 2048, 0, 0)


async def test_a_refusal_keeps_the_category_and_the_explanation_of_anthropic() -> None:
    details = {"type": "refusal", "category": "bio", "explanation": "It names a pathogen."}
    refusal = {
        "type": "message_delta",
        "delta": {"stop_reason": "refusal", "stop_sequence": None, "stop_details": details},
        "usage": {"output_tokens": 0},
    }

    reply = await anthropic([START, refusal, {"type": "message_stop"}]).send(split_request())

    assert (reply.stop_reason, reply.refusal_category) == ("refusal", "bio")
    assert reply.refusal_explanation == "It names a pathogen."
