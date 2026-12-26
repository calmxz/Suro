import json

import pytest

from suro.tutor.tutor import MessageText, echoed

REPLY = json.dumps(
    {"message": 'Cells "make" energy\n\u00e9 \U0001f600.', "rating": "none"}, ensure_ascii=True
)


def streamed(raw: str, size: int) -> str:
    text = MessageText()
    return "".join(text.feed(raw[start : start + size]) for start in range(0, len(raw), size))


@pytest.mark.parametrize("size", [1, 2, 3, 5, 7, len(REPLY)])
def test_the_message_text_comes_whole_from_pieces_of_any_size(size: int) -> None:
    # Pieces of one character split every escape, and the two halves of the emoji.
    assert streamed(REPLY, size) == 'Cells "make" energy\n\u00e9 \U0001f600.'


def test_the_message_text_stops_at_the_end_of_the_message_field() -> None:
    assert "none" not in streamed(REPLY, 4)


def test_a_reply_that_does_not_start_with_the_message_gives_no_text() -> None:
    assert streamed('{"rating": "none", "message": "Hi"}', 1) == ""


def test_the_message_text_has_no_nul_and_no_lone_surrogate() -> None:
    raw = json.dumps({"message": "Cells\x00 \ud800"}, ensure_ascii=True)

    assert streamed(raw, 1) == "Cells \ufffd"


THINKING = {"type": "thinking", "thinking": "Plan.", "signature": "c2ln"}
FALLBACK = {
    "type": "fallback",
    "from": {"model": "claude-sonnet-5-5"},
    "to": {"model": "claude-sonnet-5"},
    "trigger": {"type": "refusal", "category": None},
}
ASKED = {"type": "server_tool_use", "id": "srvtoolu_1", "name": "advisor", "input": {}}
ANSWERED = {"type": "advisor_tool_result", "tool_use_id": "srvtoolu_1", "content": {}}
UNANSWERED = {"type": "server_tool_use", "id": "srvtoolu_2", "name": "advisor", "input": {}}
TEXT = {"type": "text", "text": "{"}


def test_a_reply_with_no_fallback_goes_back_unchanged() -> None:
    content = [THINKING, ASKED, ANSWERED, TEXT]

    assert echoed(content) == content


def test_a_reply_after_a_fallback_drops_what_the_docs_drop_before_the_last_fallback() -> None:
    content = [THINKING, TEXT, ASKED, ANSWERED, UNANSWERED, FALLBACK, THINKING, FALLBACK, TEXT]

    assert echoed(content) == [TEXT, ASKED, ANSWERED, FALLBACK, FALLBACK, TEXT]
