"""What the real AI adapter sends, on the real SDK, with Anthropic replaced by a refusal."""

import json
from dataclasses import replace

import httpx2
import pytest
from anthropic import AsyncAnthropic, BadRequestError

from judge_set import __main__ as judge_set
from judge_set.answers import SET_FOLDER, load
from suro.judge import judge
from suro.outside import AiRequest
from suro.outside.anthropic import AnthropicAi
from tests.support import split_request


async def send(sent: list[httpx2.Request], request: AiRequest) -> None:
    """Puts what the adapter sends into `sent`. Anthropic turns it down."""

    async def refuse(received: httpx2.Request) -> httpx2.Response:
        await received.aread()
        sent.append(received)
        return httpx2.Response(400, json={"type": "error", "error": {"type": "x"}})

    http = httpx2.AsyncClient(transport=httpx2.MockTransport(refuse))
    with pytest.raises(BadRequestError):
        await AnthropicAi(AsyncAnthropic(api_key="test", http_client=http)).send(request)


async def test_a_call_of_the_test_set_is_the_servers_own_request_with_no_fallback() -> None:
    sent: list[httpx2.Request] = []
    answer = load(SET_FOLDER)[0]
    await send(sent, judge.request(answer.to_judge))
    [of_the_set] = judge_set.requests_of([answer], 1).values()
    await send(sent, of_the_set)

    server, test_set = (json.loads(request.content) for request in sent)
    assert server.pop("fallbacks") == "default"
    assert server == test_set
    betas = [request.headers.get("anthropic-beta", "") for request in sent]
    assert ["server-side-fallback" in beta for beta in betas] == [True, False]


async def test_a_cached_system_text_is_the_same_text_with_a_cache_mark() -> None:
    sent: list[httpx2.Request] = []
    for cached in (False, True):
        request = replace(split_request(), system="Rules.", cache_system=cached)
        await send(sent, request)

    plain, marked = (json.loads(request.content) for request in sent)
    assert marked.pop("system") == [
        {"type": "text", "text": plain.pop("system"), "cache_control": {"type": "ephemeral"}}
    ]
    assert marked == plain
