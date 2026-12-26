"""The batch adapter, on the real SDK, with Anthropic replaced by recorded bytes."""

import json
from dataclasses import replace
from decimal import Decimal

import httpx2
import pytest
from anthropic import APIConnectionError, APIStatusError, AsyncAnthropic

from suro.judge import judge
from suro.ledger import cost
from suro.outside import NotSent
from suro.outside.anthropic import AnthropicAi
from suro.outside.batches import AnthropicBatches

REQUEST = judge.request(
    judge.AnswerToJudge("Osmosis", "Water moves.", "What moves?", "Water moves.", "Water.", 1)
)
BATCH = {
    "id": "msgbatch_1",
    "type": "message_batch",
    "processing_status": "ended",
    "request_counts": {"processing": 0, "succeeded": 1, "errored": 1, "canceled": 0, "expired": 1},
    "ended_at": "2026-01-01T00:10:00Z",
    "created_at": "2026-01-01T00:00:00Z",
    "expires_at": "2026-01-02T00:00:00Z",
    "archived_at": None,
    "cancel_initiated_at": None,
    "results_url": "https://api.anthropic.com/v1/messages/batches/msgbatch_1/results",
}


def message(stop_reason: str = "end_turn", **fields: object) -> dict:
    return {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-sonnet-5-5",
        "content": [{"type": "text", "text": "{}"}],
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 1_000_000, "output_tokens": 100_000},
    } | fields


def client(
    sent: list[httpx2.Request], results: list[dict], status: str = "ended"
) -> AsyncAnthropic:
    async def handle(request: httpx2.Request) -> httpx2.Response:
        await request.aread()
        sent.append(request)
        if request.url.path.endswith("/results"):
            return httpx2.Response(200, text="\n".join(json.dumps(line) for line in results))
        if request.url.path == "/v1/messages":
            return httpx2.Response(400, json={"type": "error", "error": {"type": "x"}})
        return httpx2.Response(200, json=BATCH | {"processing_status": status})

    transport = httpx2.MockTransport(handle)
    return AsyncAnthropic(api_key="test", http_client=httpx2.AsyncClient(transport=transport))


async def test_a_batch_item_is_the_request_of_a_direct_call_with_no_fallback() -> None:
    sent: list[httpx2.Request] = []
    with pytest.raises(Exception, match="400"):
        await AnthropicAi(client(sent, [])).send(REQUEST)
    batch_id = await AnthropicBatches(client(sent, [])).send({"a": REQUEST})

    direct, batch = (json.loads(request.content) for request in sent)
    assert batch_id == "msgbatch_1"
    # A batch refuses these two fields.
    assert direct.pop("fallbacks") == "default"
    assert direct.pop("stream") is True
    assert batch == {"requests": [{"custom_id": "a", "params": direct}]}


async def test_a_cached_system_text_is_the_same_text_with_a_cache_mark() -> None:
    sent: list[httpx2.Request] = []
    requests = {
        "plain": replace(REQUEST, cache_system=False),
        "cached": replace(REQUEST, cache_system=True),
    }
    await AnthropicBatches(client(sent, [])).send(requests)

    plain, cached = (item["params"] for item in json.loads(sent[0].content)["requests"])
    assert cached.pop("system") == [
        {"type": "text", "text": plain.pop("system"), "cache_control": {"type": "ephemeral"}}
    ]
    assert cached == plain


async def test_a_batch_that_loses_its_connection_is_not_sent_again() -> None:
    tries = []

    def drop(request: httpx2.Request) -> httpx2.Response:
        tries.append(request)
        raise httpx2.ReadError("The connection dropped.")

    http = httpx2.AsyncClient(transport=httpx2.MockTransport(drop))
    with pytest.raises(APIConnectionError):
        await AnthropicBatches(AsyncAnthropic(api_key="test", http_client=http)).send(
            {"a": REQUEST}
        )

    assert len(tries) == 1


async def test_a_batch_that_anthropic_turns_down_was_not_sent() -> None:
    def refuse(request: httpx2.Request) -> httpx2.Response:
        error = {"type": "invalid_request_error", "message": "Too large."}
        return httpx2.Response(400, json={"type": "error", "error": error})

    http = httpx2.AsyncClient(transport=httpx2.MockTransport(refuse))
    with pytest.raises(NotSent, match="Too large"):
        await AnthropicBatches(AsyncAnthropic(api_key="test", http_client=http)).send(
            {"a": REQUEST}
        )


@pytest.mark.parametrize("status", [408, 409, 500])
async def test_a_batch_whose_error_proves_no_refusal_may_have_been_sent(status: int) -> None:
    def fail(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(status, json={"type": "error", "error": {"type": "x"}})

    http = httpx2.AsyncClient(transport=httpx2.MockTransport(fail))
    with pytest.raises(APIStatusError):
        await AnthropicBatches(AsyncAnthropic(api_key="test", http_client=http)).send(
            {"a": REQUEST}
        )


async def test_a_batch_with_no_key_was_not_sent() -> None:
    with pytest.raises(NotSent, match="ANTHROPIC_API_KEY"):
        await AnthropicBatches().send({"a": REQUEST})


async def test_a_batch_in_progress_has_no_replies() -> None:
    assert await AnthropicBatches(client([], [], "in_progress")).replies("msgbatch_1") is None


async def test_the_replies_of_a_batch_keep_their_ids_and_an_item_without_one_its_reason() -> None:
    refusal = {"type": "refusal", "category": "bio", "explanation": "It names a germ."}
    results = [
        {"custom_id": "late", "result": {"type": "expired"}},
        {
            "custom_id": "bad",
            "result": {
                "type": "errored",
                "error": {
                    "type": "error",
                    "error": {"type": "invalid_request_error", "message": "No."},
                    "request_id": None,
                },
            },
        },
        {
            "custom_id": "refused",
            "result": {"type": "succeeded", "message": message("refusal", stop_details=refusal)},
        },
        {"custom_id": "good", "result": {"type": "succeeded", "message": message()}},
    ]

    replies = await AnthropicBatches(client([], results)).replies("msgbatch_1")

    assert replies is not None
    assert replies["late"] == "expired"
    assert replies["bad"] == "invalid_request_error: No."
    refused, good = replies["refused"], replies["good"]
    assert not isinstance(refused, str) and not isinstance(good, str)
    assert (refused.stop_reason, refused.refusal_category) == ("refusal", "bio")
    assert refused.refusal_explanation == "It names a germ."
    assert good.text() == "{}"
    # $2 for the input and $1 for the output, before the discount of the batch.
    assert cost(good.attempts[0]) == Decimal(3)
