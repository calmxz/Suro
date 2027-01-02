"""The one boundary between Suro and every outside service, and the clock.

Add each new outside service here, so that a test can replace it.
"""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, Protocol

Effort = Literal["low", "medium", "high", "xhigh", "max"]

# A hard limit on one AI call. The expiry of a step must be longer: see STEP_EXPIRY.
CALL_TIME_LIMIT = timedelta(minutes=20)

# Our own stop reasons. The API has no stop reason with a colon.
NO_REPLY = "suro:no_reply"  # The call raised.
BROKEN_OFF = "suro:broken_off"
TOO_LONG = "suro:too_long"
# The stop reasons of a material that is too long for the model.
TOO_LONG_STOP_REASONS = {TOO_LONG, "model_context_window_exceeded"}

ADVISOR_TOOL_TYPE = "advisor_20260301"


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
    # Tool definitions in the shape of the Messages API. A conversation keeps the same ones.
    tools: tuple[dict[str, Any], ...] = ()
    # The API's own cache breakpoint at the end of the request, which moves as a conversation grows.
    cache_to_the_end: bool = False
    # A cache breakpoint after the system text, for calls that share it. A message can have its own.
    cache_system: bool = False
    # A limit of its own for this call. None means CALL_TIME_LIMIT, read when the call runs.
    time_limit: timedelta | None = None
    # After a refusal, another model answers. Only the test sets of the judge and the tutor turn
    # this off.
    fallback: bool = True


@dataclass(frozen=True)
class Attempt:
    """The token counts of one model that ran for a request."""

    model: str
    input_tokens: int
    output_tokens: int
    cache_write_tokens: int
    cache_read_tokens: int


def text_of(content: list[dict[str, Any]]) -> str:
    """The text of a reply, from its content blocks."""
    text = ""
    # After a fallback, the next model continues the text of the one before it. Any other text block
    # starts the reply again, and the one before it can hold unfinished JSON. A blank one holds nothing.
    continues = False
    for block in content:
        if block["type"] == "fallback":
            continues = True
        elif block["type"] == "text" and block["text"].strip():
            text = text + block["text"] if continues else block["text"]
            continues = False
    return text


@dataclass(frozen=True)
class AiReply:
    content: list[dict[str, Any]]
    stop_reason: str
    refusal_category: str | None
    model: str | None  # The model that served the reply, if one did.
    request_id: str | None
    attempts: list[Attempt]
    output_estimated: bool = False
    # The models that refused, in order, also when a fallback then served the reply.
    refused_by: tuple[str, ...] = ()
    # The first of them wrote some text before it refused.
    refused_in_part: bool = False
    # Why the last model refused, in the words of Anthropic. It is not for the learner.
    refusal_explanation: str | None = None
    # The part of the output tokens that was thinking. None: the API gave no count for the whole
    # reply, such as when more than one model ran.
    thinking_tokens: int | None = None

    def text(self) -> str:
        return text_of(self.content)


class CancelledWithReply(asyncio.CancelledError):
    """A stop from outside after the reply started. It carries the reply so far for the ledger."""

    def __init__(self, reply: AiReply) -> None:
        super().__init__()
        self.reply = reply


class Ai(Protocol):
    async def send(
        self, request: AiRequest, on_text: Callable[[str], None] | None = None
    ) -> AiReply:
        """Calls the AI. With on_text, each piece of the reply's text goes to on_text on arrival."""
        ...

    async def upload(self, name: str, data: bytes, media_type: str) -> str:
        """Uploads a file once, with no expiry, and returns its file_id."""
        ...

    async def delete_file(self, file_id: str) -> None:
        """Deletes an uploaded file. A file that is gone already counts as deleted."""
        ...


class Storage(Protocol):
    async def save(self, name: str, data: bytes) -> str:
        """Saves Suro's own copy of a material, and returns where it is."""
        ...

    async def load(self, path: str) -> bytes:
        """Reads Suro's own copy of a material."""
        ...

    async def delete(self, path: str) -> None:
        """Deletes Suro's own copy of a material. A copy that is gone counts as deleted."""
        ...


# A place on an image: left, top, right, and bottom, as parts of the image from 0 to 1.
type Box = tuple[float, float, float, float]


@dataclass(frozen=True)
class OcrPage:
    """What the OCR read on a page, and how sure it is, from 0 to 1."""

    text: str
    confidence: float
    # Where each line of the text is: left, top, right, and bottom, as parts of the image from 0 to
    # 1. Empty when the service sends no positions.
    boxes: tuple[Box, ...] = ()


class Ocr(Protocol):
    async def read(self, image: bytes) -> OcrPage:
        """Reads the text of the image of a page. It raises when the service fails."""
        ...


class NoKeysNow(Exception):
    """The service that signs the tokens does not answer, so nobody knows whether one is valid."""


class Access(Protocol):
    async def allows(self, token: str) -> bool:
        """Whether the token proves that Suro may answer the request. It can raise NoKeysNow."""
        ...


class Clock(Protocol):
    def now(self) -> datetime: ...


@dataclass(frozen=True)
class OutsideServices:
    ai: Ai
    clock: Clock
    storage: Storage
    # None on the owner's computer, where nothing stands in front of Suro.
    access: Access | None = None
    # The scheduled job, which does not go through Cloudflare.
    job: Access | None = None
    # Runs in a thread after the start, for what the first page does not need.
    after_start: Callable[[], None] | None = None
    # None: there is no OCR, and Suro asks the learner about each page that needs it.
    ocr: Ocr | None = None


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)
