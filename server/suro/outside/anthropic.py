"""The real calls to Anthropic, with refusals and broken-off replies."""

import asyncio
import logging
import math
import os
from collections.abc import Callable
from dataclasses import replace
from typing import Any, cast

from anthropic import APIStatusError, AsyncAnthropic, omit
from anthropic._utils import _json as sdk_json
from anthropic.lib.streaming import BetaAsyncMessageStream
from anthropic.types.beta import (
    BetaFallbackBlock,
    BetaMessage,
    BetaMessageParam,
    BetaOutputConfigParam,
    BetaToolUnionParam,
)

from suro.database import refuse_inside_a_transaction
from suro.outside import (
    BROKEN_OFF,
    CALL_TIME_LIMIT,
    TOO_LONG,
    AiReply,
    AiRequest,
    Attempt,
    CancelledWithReply,
)

log = logging.getLogger(__name__)

# A cautious estimate of the output of a reply that broke off.
CHARACTERS_PER_TOKEN = 3

ADVISOR_TOOL = "advisor_20260301"

# A reply can hold a lone surrogate, and it goes back to the API unchanged. The SDK writes a
# request as UTF-8, which cannot hold one, so it writes each character outside ASCII as an escape.
sdk_json.encoder = sdk_json._CustomEncoder(
    ensure_ascii=True, separators=(",", ":"), allow_nan=False
)


class AnthropicAi:
    """The real AI. Each call costs money."""

    def __init__(self, client: AsyncAnthropic | None = None) -> None:
        self._client = client

    def client(self) -> AsyncAnthropic:
        # Made at the first use, so that a start with no key still works.
        if self._client is None:
            key = os.environ.get("ANTHROPIC_API_KEY")
            if not key:
                log.error("ANTHROPIC_API_KEY is not set, so Suro cannot call the AI.")
                raise RuntimeError("ANTHROPIC_API_KEY is not set.")
            self._client = AsyncAnthropic(api_key=key)
        return self._client

    async def upload(self, name: str, data: bytes, media_type: str) -> str:
        refuse_inside_a_transaction()
        return (await self.client().files.upload(file=(name, data, media_type))).id

    async def send(self, request: AiRequest) -> AiReply:
        return await self.stream(request, lambda _: None)

    async def stream(self, request: AiRequest, on_text: Callable[[str], None]) -> AiReply:
        refuse_inside_a_transaction()
        output_config: BetaOutputConfigParam = {"effort": request.effort}
        if request.output_schema is not None:
            output_config["format"] = {"type": "json_schema", "schema": request.output_schema}
        betas = ["server-side-fallback-2026-07-01"]
        if any(tool.get("type") == ADVISOR_TOOL for tool in request.tools):
            betas.append("advisor-tool-2026-03-01")
        replying_stream = None
        finished = False
        try:
            async with (
                asyncio.timeout(CALL_TIME_LIMIT.total_seconds()),
                self.client().beta.messages.stream(
                    model=request.model,
                    max_tokens=request.max_tokens,
                    system=request.system,
                    messages=cast("list[BetaMessageParam]", request.messages),
                    output_config=output_config,
                    tools=cast("list[BetaToolUnionParam]", list(request.tools)) or omit,
                    cache_control={"type": "ephemeral"} if request.cache_to_the_end else omit,
                    fallbacks="default",
                    betas=betas,
                ) as stream,
            ):
                async for event in stream:
                    if event.type == "message_start":
                        replying_stream = stream
                    elif event.type == "content_block_delta" and event.delta.type == "text_delta":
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


def too_long(error: APIStatusError) -> bool:
    """Whether Anthropic refused a request because the material is too long for the model."""
    if error.error_code == "document_text_limit_exceeded":
        return True
    # The docs give only the message text for this one: see the context windows page.
    message = (error.api_message or "").lower()
    return error.type == "invalid_request_error" and "prompt is too long" in message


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
        writer = next(
            (
                getattr(i, "model", None)
                for i in reversed(iterations)
                if i.type != "advisor_message"
            ),
            None,
        )
        rest = Attempt(writer or request.model, 0, _tokens(after), 0, 0)
        return replace(
            reply, stop_reason=BROKEN_OFF, attempts=[*reply.attempts, rest], output_estimated=True
        )
    # Each model that ran read the input, and wrote the blocks up to its own fallback block.
    [counted] = reply.attempts
    fallbacks = (block for block in snapshot.content if isinstance(block, BetaFallbackBlock))
    written = [(next((b.from_.model for b in fallbacks), counted.model), 0)]
    for block in snapshot.content:
        if isinstance(block, BetaFallbackBlock):
            written.append((block.to.model, 0))
        else:
            model, characters = written[-1]
            characters += len(getattr(block, "text", "") or "")
            characters += len(getattr(block, "thinking", "") or "")
            written[-1] = (model, characters)
    attempts = [
        replace(counted, model=model, output_tokens=math.ceil(n / CHARACTERS_PER_TOKEN))
        for model, n in written
    ]
    # The output count that the stream reported belongs to its last attempt only.
    last = attempts[-1]
    attempts[-1] = replace(last, output_tokens=max(last.output_tokens, counted.output_tokens))
    # No count came for an advisor call yet. It read about the whole input, and its output can
    # reach its cap.
    advisor = next((tool for tool in request.tools if tool.get("type") == ADVISOR_TOOL), None)
    if advisor is not None:
        read = counted.input_tokens + counted.cache_write_tokens + counted.cache_read_tokens
        attempts += [
            Attempt(advisor["model"], read, advisor.get("max_tokens") or 0, 0, 0)
            for block in snapshot.content
            if block.type == "server_tool_use" and block.name == "advisor"
        ]
    return replace(reply, stop_reason=BROKEN_OFF, attempts=attempts, output_estimated=True)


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
    # After a fallback served the reply, only its fallback blocks name the category.
    categories = [message.stop_details.category if message.stop_details else None] + [
        block.trigger.category for block in message.content if block.type == "fallback"
    ]
    return AiReply(
        content=[block.to_dict() for block in message.content],
        stop_reason=message.stop_reason or "",
        refusal_category=next((c for c in categories if c is not None), None),
        model=message.model,
        request_id=request_id,
        attempts=attempts,
    )
