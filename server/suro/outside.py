"""The one boundary between Suro and every outside service, and the clock.

Add each new outside service here, so that a test can replace it.
"""

import asyncio
import logging
import math
import os
import secrets
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal, Protocol, cast

from anthropic import APIStatusError, AsyncAnthropic
from anthropic.lib.streaming import BetaAsyncMessageStream
from anthropic.types.beta import (
    BetaFallbackBlock,
    BetaMessage,
    BetaMessageParam,
    BetaOutputConfigParam,
)

from suro.database import refuse_inside_a_transaction

log = logging.getLogger(__name__)

Effort = Literal["low", "medium", "high", "xhigh", "max"]

# A hard limit on one AI call. The expiry of a step must be longer: see STEP_EXPIRY.
CALL_TIME_LIMIT = timedelta(minutes=20)

# Our own stop reasons. The API has no stop reason with a colon.
NO_REPLY = "suro:no_reply"  # The call raised.
BROKEN_OFF = "suro:broken_off"
TOO_LONG = "suro:too_long"
# The stop reasons of a material that is too long for the model.
TOO_LONG_STOP_REASONS = {TOO_LONG, "model_context_window_exceeded"}

# A cautious estimate of the output of a reply that broke off.
CHARACTERS_PER_TOKEN = 3


@dataclass(frozen=True)
class AiRequest:
    job: str
    model: str
    effort: Effort
    system: str
    # Messages in the shape of the Messages API.
    messages: list[dict[str, Any]]
    output_schema: dict[str, Any] | None
    max_tokens: int


@dataclass(frozen=True)
class Attempt:
    """The token counts of one model that ran for a request."""

    model: str
    input_tokens: int
    output_tokens: int
    cache_write_tokens: int
    cache_read_tokens: int


@dataclass(frozen=True)
class AiReply:
    content: list[dict[str, Any]]
    stop_reason: str
    refusal_category: str | None
    model: str | None  # The model that served the reply, if one did.
    request_id: str | None
    attempts: list[Attempt]
    output_estimated: bool = False

    def text(self) -> str:
        # After a fallback, the next model continues the text of the one before it.
        return "".join(block["text"] for block in self.content if block["type"] == "text")


class CancelledWithReply(asyncio.CancelledError):
    """A stop from outside after the reply started. It carries the reply so far for the ledger."""

    def __init__(self, reply: AiReply) -> None:
        super().__init__()
        self.reply = reply


class Ai(Protocol):
    async def send(self, request: AiRequest) -> AiReply: ...

    async def upload(self, name: str, data: bytes, media_type: str) -> str:
        """Uploads a file once, with no expiry, and returns its file_id."""
        ...


class Storage(Protocol):
    async def save(self, name: str, data: bytes) -> str:
        """Saves Suro's own copy of a material, and returns where it is."""
        ...

    async def load(self, path: str) -> bytes:
        """Reads Suro's own copy of a material."""
        ...


class Clock(Protocol):
    def now(self) -> datetime: ...


@dataclass(frozen=True)
class OutsideServices:
    ai: Ai
    clock: Clock
    storage: Storage


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class LocalStorage:
    """A folder on this computer. Cloud storage replaces it later."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    async def save(self, name: str, data: bytes) -> str:
        refuse_inside_a_transaction()
        # The random part keeps two databases that share the folder apart.
        stem, suffix = os.path.splitext(name)
        path = self.folder / f"{stem}-{secrets.token_hex(8)}{suffix}"
        await asyncio.to_thread(self.folder.mkdir, parents=True, exist_ok=True)
        await asyncio.to_thread(_write_new_file, path, data)
        return str(path)

    async def load(self, path: str) -> bytes:
        refuse_inside_a_transaction()
        return await asyncio.to_thread(Path(path).read_bytes)


def _write_new_file(path: Path, data: bytes) -> None:
    # Mode "x" never overwrites a file.
    with path.open("xb") as file:
        file.write(data)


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
        refuse_inside_a_transaction()
        output_config: BetaOutputConfigParam = {"effort": request.effort}
        if request.output_schema is not None:
            output_config["format"] = {"type": "json_schema", "schema": request.output_schema}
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
                    fallbacks="default",
                    betas=["server-side-fallback-2026-07-01"],
                ) as stream,
            ):
                async for event in stream:
                    if event.type == "message_start":
                        replying_stream = stream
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
    if snapshot.usage.iterations:
        return replace(reply, stop_reason=BROKEN_OFF)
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
    return replace(reply, stop_reason=BROKEN_OFF, attempts=attempts, output_estimated=True)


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
