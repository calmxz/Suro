"""The real calls to Anthropic, with refusals and broken-off replies."""

import asyncio
import logging
import math
import os
from collections.abc import Callable
from dataclasses import replace
from itertools import takewhile
from typing import Any

# Lazy, because these are most of the files that a start would read: see load_libraries.
lazy from anthropic import (
    APIStatusError,
    AsyncAnthropic,
    NotFoundError,
    WorkloadIdentityCredentials,
    omit,
)
lazy from anthropic.lib.streaming import BetaAsyncMessageStream
lazy from anthropic.types.beta import (
    BetaFallbackBlock,
    BetaMessage,
    BetaOutputConfigParam,
)
lazy from google.auth.transport.requests import Request
lazy from google.oauth2 import id_token

from suro.database import refuse_inside_a_transaction
from suro.outside import (
    ADVISOR_TOOL_TYPE,
    BROKEN_OFF,
    CALL_TIME_LIMIT,
    TOO_LONG,
    AiReply,
    AiRequest,
    Attempt,
    CancelledWithReply,
)
from suro.settings import KeylessSettings

log = logging.getLogger(__name__)

# A cautious estimate of the output of a reply that broke off.
CHARACTERS_PER_TOKEN = 3
# Seconds for one try of a deletion. The SDK waits 10 minutes by default.
DELETE_TIMEOUT = 30


def load_libraries() -> None:
    """Loads what the first AI call needs. It takes seconds on Cloud Run, so it runs in a thread."""
    _ = (AsyncAnthropic, BetaAsyncMessageStream, BetaMessage, Request, id_token)


def google_identity() -> str:
    """A token in which Google says which service account this server has."""
    return id_token.fetch_id_token(Request(), "https://api.anthropic.com")


class AnthropicAi:
    """The real AI. Each call costs money."""

    def __init__(
        self, client: AsyncAnthropic | None = None, *, keyless: KeylessSettings | None = None
    ) -> None:
        self._client = client
        self._keyless = keyless

    async def client(self) -> AsyncAnthropic:
        """The client, made at the first use, so that a start with no key still works."""
        if self._client is None:
            # In a thread, because a name of the library would stop the whole server until the
            # library has loaded.
            await asyncio.to_thread(load_libraries)
        # Another call can have made it during the wait.
        if self._client is None:
            self._client = self._new_client()
        return self._client

    def _new_client(self) -> AsyncAnthropic:
        # Online, the service account of the server signs in, so no key exists there: see ADR 0030.
        if self._keyless is not None:
            return AsyncAnthropic(
                credentials=WorkloadIdentityCredentials(
                    identity_token_provider=google_identity,
                    federation_rule_id=self._keyless.rule,
                    organization_id=self._keyless.organization,
                    service_account_id=self._keyless.account,
                )
            )
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            log.error("ANTHROPIC_API_KEY is not set, so Suro cannot call the AI.")
            raise RuntimeError("ANTHROPIC_API_KEY is not set.")
        return AsyncAnthropic(api_key=key)

    async def upload(self, name: str, data: bytes, media_type: str) -> str:
        refuse_inside_a_transaction()
        return (await (await self.client()).files.upload(file=(name, data, media_type))).id

    async def delete_file(self, file_id: str) -> None:
        refuse_inside_a_transaction()
        client = await self.client()
        try:
            await client.files.delete(file_id, timeout=DELETE_TIMEOUT)
        except NotFoundError:
            log.warning("A file that Suro deletes is already gone at Anthropic.")

    async def send(
        self, request: AiRequest, on_text: Callable[[str], None] | None = None
    ) -> AiReply:
        refuse_inside_a_transaction()
        betas = ["server-side-fallback-2026-07-01"] if request.fallback else []
        if any(tool.get("type") == ADVISOR_TOOL_TYPE for tool in request.tools):
            betas.append("advisor-tool-2026-03-01")
        time_limit = CALL_TIME_LIMIT if request.time_limit is None else request.time_limit
        client = await self.client()
        replying_stream = None
        finished = False
        try:
            async with (
                asyncio.timeout(time_limit.total_seconds()),
                client.beta.messages.stream(
                    **message_params(request),
                    fallbacks="default" if request.fallback else omit,
                    betas=betas or omit,
                ) as stream,
            ):
                async for event in stream:
                    if event.type == "message_start":
                        replying_stream = stream
                    elif event.type == "content_block_delta" and event.delta.type == "text_delta":
                        if on_text is not None:
                            on_text(event.delta.text)
                    elif event.type == "message_stop":
                        finished = True
                message = await stream.get_final_message()
        except asyncio.CancelledError as error:
            # A stop from outside, such as a forced stop of the server. It goes on.
            if replying_stream is None:
                raise
            raise CancelledWithReply(broken_off(replying_stream, request)) from error
        except Exception as error:
            if isinstance(error, APIStatusError) and too_long(error):
                log.warning("The material is too long for the model: %s", error.api_message)
                return AiReply([], TOO_LONG, None, None, error.request_id, [])
            # The time limit, or a broken connection. Before the reply started, nothing is paid.
            if replying_stream is None:
                raise
            log.exception("The AI call broke off after its reply started.")
            return broken_off(replying_stream, request)
        if not finished or message.stop_reason is None:
            log.error("The AI stream ended before its reply was finished.")
            return broken_off(stream, request)
        return reply_from_message(message, model_asked=request.model, request_id=stream.request_id)


def message_params(request: AiRequest) -> dict[str, Any]:
    """The body of a call, without its fallback."""
    output_config: BetaOutputConfigParam = {"effort": request.effort}
    if request.output_schema is not None:
        output_config["format"] = {"type": "json_schema", "schema": request.output_schema}
    params: dict[str, Any] = {
        "model": request.model,
        "max_tokens": request.max_tokens,
        "system": request.system,
        "messages": request.messages,
        "output_config": output_config,
    }
    if request.cache_system:
        cached = {"type": "text", "text": request.system, "cache_control": {"type": "ephemeral"}}
        params["system"] = [cached]
    if request.tools:
        params["tools"] = list(request.tools)
    if request.cache_to_the_end:
        params["cache_control"] = {"type": "ephemeral"}
    return params


def too_long(error: APIStatusError) -> bool:
    """Whether Anthropic refused a request because the material is too long for the model."""
    if error.error_code == "document_text_limit_exceeded":
        return True
    # The docs give only the message text for this one: see the context windows page.
    message = (error.api_message or "").lower()
    return error.type == "invalid_request_error" and "prompt is too long" in message


def turned_down(error: Exception) -> bool:
    """Whether Anthropic found a fault in this one request, so that another request can still work.

    A spend limit and an empty balance also give a 400, and only their message tells them apart: see
    the errors page of the docs.
    """
    if not isinstance(error, APIStatusError) or error.status_code not in (400, 413, 422):
        return False
    message = (error.api_message or "").lower()
    return not any(words in message for words in ("credit balance", "usage limit", "spend limit"))


def broken_off(stream: BetaAsyncMessageStream[Any], request: AiRequest) -> AiReply:
    """The reply so far of a stream whose reply started."""
    snapshot = stream.current_message_snapshot
    reply = reply_from_message(snapshot, model_asked=request.model, request_id=stream.request_id)
    iterations = snapshot.usage.iterations
    if iterations:
        if iterations[-1].type != "advisor_message":
            return replace(reply, stop_reason=BROKEN_OFF)
        # The counts came after an advisor call, so the output after its result is not in them.
        results = [i for i, b in enumerate(snapshot.content) if b.type == "advisor_tool_result"]
        after = snapshot.content[results[-1] + 1 :] if results else []
        # The writer's second pass read again all that came before it. The input that it gets here
        # is priced as if none of it came from the cache, so it errs on the high side.
        passes = [n for n, i in enumerate(iterations) if i.type != "advisor_message"]
        writer, read = None, 0
        if passes:
            last = iterations[passes[-1]]
            writer = getattr(last, "model", None)
            read = (
                last.input_tokens
                + last.cache_creation_input_tokens
                + last.cache_read_input_tokens
                + sum(i.output_tokens for i in iterations[passes[-1] :])
            )
        rest = Attempt(writer or request.model, read, _tokens(after), 0, 0)
        return replace(
            reply,
            stop_reason=BROKEN_OFF,
            attempts=[*reply.attempts, rest],
            output_estimated=True,
            thinking_tokens=None,
        )
    # Each model that ran read the input, and wrote the blocks up to its own fallback block.
    [counted] = reply.attempts
    fallbacks = (block for block in snapshot.content if isinstance(block, BetaFallbackBlock))
    written: list[tuple[str, list[Any]]] = [
        (next((b.from_.model for b in fallbacks), counted.model), [])
    ]
    for block in snapshot.content:
        if isinstance(block, BetaFallbackBlock):
            written.append((block.to.model, []))
        else:
            written[-1][1].append(block)
    attempts = [
        replace(counted, model=model, output_tokens=_tokens(blocks)) for model, blocks in written
    ]
    # The output count that the stream reported belongs to its last attempt only.
    last = attempts[-1]
    attempts[-1] = replace(last, output_tokens=max(last.output_tokens, counted.output_tokens))
    # No count came for an advisor call yet. It read about the whole input, and its output can
    # reach its cap.
    advisor = next((tool for tool in request.tools if tool.get("type") == ADVISOR_TOOL_TYPE), None)
    if advisor is not None:
        read = counted.input_tokens + counted.cache_write_tokens + counted.cache_read_tokens
        attempts += [
            Attempt(advisor["model"], read, advisor.get("max_tokens") or 0, 0, 0)
            for block in snapshot.content
            if block.type == "server_tool_use" and block.name == "advisor"
        ]
    return replace(
        reply,
        stop_reason=BROKEN_OFF,
        attempts=attempts,
        output_estimated=True,
        thinking_tokens=None,
    )


def _tokens(blocks: list[Any]) -> int:
    """An estimate of the output tokens of these blocks."""
    characters = sum(
        len(getattr(b, "text", "") or "") + len(getattr(b, "thinking", "") or "") for b in blocks
    )
    return math.ceil(characters / CHARACTERS_PER_TOKEN)


def reply_from_message(
    message: BetaMessage, *, model_asked: str, request_id: str | None
) -> AiReply:
    usage = message.usage
    if usage.iterations:
        # The top-level usage is only the last attempt, so it is not added.
        attempts = [
            Attempt(
                model=getattr(attempt, "model", None) or model_asked,
                input_tokens=attempt.input_tokens,
                output_tokens=attempt.output_tokens,
                cache_write_tokens=attempt.cache_creation_input_tokens,
                cache_read_tokens=attempt.cache_read_input_tokens,
            )
            for attempt in usage.iterations
        ]
    else:
        attempts = [
            Attempt(
                model=message.model,
                input_tokens=usage.input_tokens,
                output_tokens=usage.output_tokens,
                cache_write_tokens=usage.cache_creation_input_tokens or 0,
                cache_read_tokens=usage.cache_read_input_tokens or 0,
            )
        ]
    fallbacks = [block for block in message.content if block.type == "fallback"]
    refused_by = [block.from_.model for block in fallbacks]
    if message.stop_reason == "refusal":
        refused_by.append(message.model)
    before = takewhile(lambda block: block.type != "fallback", message.content)
    # After a fallback served the reply, only its fallback blocks name the category.
    categories = [message.stop_details.category if message.stop_details else None] + [
        block.trigger.category for block in fallbacks
    ]
    # The count covers only the last model after a fallback, and never the advisor.
    details = usage.output_tokens_details if len(attempts) == 1 else None
    return AiReply(
        content=[block.to_dict() for block in message.content],
        stop_reason=message.stop_reason or "",
        refusal_category=next((c for c in categories if c is not None), None),
        model=message.model,
        request_id=request_id,
        attempts=attempts,
        refused_by=tuple(dict.fromkeys(refused_by)),
        refusal_explanation=message.stop_details.explanation if message.stop_details else None,
        refused_in_part=bool(refused_by) and any(b.type == "text" and b.text for b in before),
        thinking_tokens=details.thinking_tokens if details else None,
    )
