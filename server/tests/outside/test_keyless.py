"""The sign-in of the server at Anthropic with no key, with Google and Anthropic replaced."""

import json

import httpx2
import pytest

from suro.outside import anthropic as outside
from suro.outside.anthropic import AnthropicAi


async def test_a_server_with_a_federation_rule_signs_in_with_its_google_account(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    exchanges: list[dict[str, str]] = []
    signed_in: list[str | None] = []

    def handle(request: httpx2.Request) -> httpx2.Response:
        if request.url.path == "/v1/oauth/token":
            exchanges.append(json.loads(request.content))
            reply = {"access_token": "short-lived", "token_type": "Bearer", "expires_in": 600}
            return httpx2.Response(200, json=reply)
        assert "x-api-key" not in request.headers
        signed_in.append(request.headers.get("authorization"))
        return httpx2.Response(200, json={"id": "file_1", "type": "file_deleted"})

    async def handle_later(_: object, request: httpx2.Request) -> httpx2.Response:
        await request.aread()
        return handle(request)

    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", lambda _, r: handle(r))
    monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", handle_later)
    monkeypatch.setattr(outside, "google_identity", lambda: "signed by Google")
    monkeypatch.setenv("ANTHROPIC_FEDERATION_RULE_ID", "fdrl_1")
    monkeypatch.setenv("ANTHROPIC_ORGANIZATION_ID", "org-1")
    monkeypatch.setenv("ANTHROPIC_SERVICE_ACCOUNT_ID", "svac_1")
    ai = AnthropicAi()

    await ai.delete_file("file_1")
    await ai.delete_file("file_1")

    # One exchange serves both calls.
    assert [(e["assertion"], e["federation_rule_id"]) for e in exchanges] == [
        ("signed by Google", "fdrl_1")
    ]
    assert signed_in == ["Bearer short-lived"] * 2
