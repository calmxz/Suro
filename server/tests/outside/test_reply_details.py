"""What the adapter keeps of a reply: the thinking tokens, a stop reason that the SDK does not know, and
the text of a reply with more than one text block.
"""

import json
from dataclasses import replace
from typing import Any

import httpx
import pytest
from anthropic.types.beta import BetaMessage

from suro.database import Database
from suro.outside import BROKEN_OFF, AiReply, Attempt
from suro.outside.anthropic import reply_from_message
from tests.outside.test_anthropic_ai import (
    FULL,
    START,
    TEXT_START,
    WIRE_BLOCKS,
    anthropic,
    text,
    wire_events,
)
from tests.support import OFF_SCHEMA, ScriptedAi, ai_reply, give_text, ledger_lines, split_request
from tests.test_spending import fallback_message

THOUGHT = {"output_tokens_details": {"thinking_tokens": 163}}


def ended(stop_reason: str = "end_turn", usage: dict[str, Any] | None = None) -> list[dict]:
    """The last events of a stream."""
    delta = {"stop_reason": stop_reason, "stop_sequence": None}
    return [
        {"type": "message_delta", "delta": delta, "usage": {"output_tokens": 900} | (usage or {})},
        {"type": "message_stop"},
    ]


def of_a_fallback() -> AiReply:
    data = json.loads(fallback_message().to_json())
    data["usage"] |= THOUGHT
    message = BetaMessage.model_validate(data)
    return reply_from_message(message, model_asked="claude-sonnet-5-5", request_id=None)


async def test_a_stream_gives_the_thinking_tokens_of_its_reply() -> None:
    reply = await anthropic([*FULL[:-2], *ended(usage=THOUGHT)]).send(split_request())

    assert reply.thinking_tokens == 163
    assert reply.attempts[0].output_tokens == 900


async def test_a_reply_with_no_count_of_the_thinking_has_none_and_not_zero() -> None:
    assert (await anthropic(FULL).send(split_request())).thinking_tokens is None


def test_a_count_that_covers_only_the_last_of_two_models_is_left_out() -> None:
    assert len(of_a_fallback().attempts) == 2
    assert of_a_fallback().thinking_tokens is None


async def test_a_reply_that_broke_off_does_not_keep_the_count_of_its_start() -> None:
    begun = json.loads(json.dumps(START))
    begun["message"]["usage"] |= {"output_tokens_details": {"thinking_tokens": 0}}
    events = [begun, TEXT_START, text("x" * 300)]

    reply = await anthropic(events, then="drop").send(split_request())

    assert (reply.stop_reason, reply.output_estimated) == (BROKEN_OFF, True)
    assert reply.thinking_tokens is None


@pytest.mark.parametrize("content", [[], FULL[1:4]], ids=["no content", "some text"])
async def test_a_reply_that_never_matched_its_schema_keeps_its_stop_reason_and_its_cost(
    content: list[dict],
) -> None:
    events = [START, *content, *ended(OFF_SCHEMA)]

    reply = await anthropic(events).send(split_request())

    assert (reply.stop_reason, reply.output_estimated) == (OFF_SCHEMA, False)
    assert reply.attempts == [Attempt("claude-sonnet-5-5", 1_000_000, 900, 300, 200)]


THINKING, ADVISOR_CALL, ADVICE, FALLBACK, WHOLE = WIRE_BLOCKS
UNFINISHED = {"type": "text", "text": '{"message": "H'}
REST = {"type": "text", "text": 'i"}'}
EMPTY = {"type": "text", "text": ""}
BLANK = {"type": "text", "text": "\n"}


@pytest.mark.parametrize(
    "blocks",
    [
        [UNFINISHED, WHOLE],
        [UNFINISHED, THINKING, WHOLE],
        [UNFINISHED, ADVISOR_CALL, ADVICE, WHOLE],
        [UNFINISHED, FALLBACK, REST],
        [UNFINISHED, FALLBACK, THINKING, REST],
        [UNFINISHED, WHOLE, UNFINISHED, FALLBACK, REST],
        [UNFINISHED, FALLBACK, UNFINISHED, WHOLE],
        [WHOLE, EMPTY],
        [WHOLE, BLANK],
        [UNFINISHED, FALLBACK, EMPTY, REST],
    ],
    ids=[
        "written again",
        "written again after thinking",
        "written again after advice",
        "continued by a fallback",
        "continued by a fallback that thinks first",
        "written again and then continued by a fallback",
        "written again by a fallback",
        "then an empty block",
        "then a blank block",
        "continued by a fallback after an empty block",
    ],
)
async def test_the_text_of_a_reply_leaves_out_json_that_the_model_wrote_again(
    blocks: list[dict],
) -> None:
    reply = await anthropic(wire_events(blocks)).send(split_request())

    assert reply.text() == WHOLE["text"]


async def test_the_ledger_saves_the_thinking_tokens_and_leaves_an_unknown_count_empty(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.replies = [replace(ai_reply(), thinking_tokens=163)]

    await give_text(client)

    saved = {line.job: line.thinking_tokens for line in await ledger_lines(empty_database)}
    assert saved == {"reading_check": None, "split": 163}
