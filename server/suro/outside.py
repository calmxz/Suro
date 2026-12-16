"""The one boundary between Suro and every outside service, and the clock.

Add each new outside service here, so that a test can replace it.
"""

import asyncio
import logging
import os
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, Protocol, cast

from anthropic import AsyncAnthropic
from anthropic.types.beta import BetaMessage, BetaMessageParam, BetaOutputConfigParam

from suro.database import refuse_inside_a_transaction

log = logging.getLogger(__name__)

Effort = Literal["low", "medium", "high", "xhigh", "max"]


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
    model: str
    request_id: str | None
    attempts: list[Attempt]

    def text(self) -> str:
        # After a fallback, the next model continues the text of the one before it.
        return "".join(block["text"] for block in self.content if block["type"] == "text")


class Ai(Protocol):
    async def send(self, request: AiRequest) -> AiReply: ...

    async def upload(self, name: str, data: bytes, media_type: str) -> str:
        """Uploads a file once, with no expiry, and returns its file_id."""
        ...


class Storage(Protocol):
    async def save(self, name: str, data: bytes) -> str:
        """Saves Suro's own copy of a material, and returns where it is."""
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
        path = self.folder / name
        await asyncio.to_thread(self.folder.mkdir, parents=True, exist_ok=True)
        await asyncio.to_thread(path.write_bytes, data)
        return str(path)


class AnthropicAi:
    """The real AI. Each call costs money."""

    def __init__(self) -> None:
        self._client: AsyncAnthropic | None = None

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
        async with self.client().beta.messages.stream(
            model=request.model,
            max_tokens=request.max_tokens,
            system=request.system,
            messages=cast("list[BetaMessageParam]", request.messages),
            output_config=output_config,
            fallbacks="default",
            betas=["server-side-fallback-2026-07-01"],
        ) as stream:
            message = await stream.get_final_message()
        return reply_from_message(message, model_asked=request.model, request_id=stream.request_id)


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
