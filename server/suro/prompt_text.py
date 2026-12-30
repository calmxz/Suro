"""Puts a text that a model or a material wrote into a message to a model.

No such text can leave its quotes or its line. No helper here escapes a tag: see judge.message.
The type LiteralString marks what is safe in a note: fixed text, and what as_json, quoted, and
digits return. tutor.note accepts nothing else, so the type checker refuses a raw text in a note.
"""

import json
import re
from typing import Any, LiteralString, cast

# Each line break of Unicode is a control character, or one of the last two.
_BREAKS = "\x00-\x1f\x7f-\x9f\u2028\u2029"
_BREAK = re.compile(f"[{_BREAKS}]")
_BREAKS_IN_A_ROW = re.compile(f"[{_BREAKS}]+")


def as_json(value: Any) -> LiteralString:
    """The value as JSON on one line. JSON itself leaves some line breaks as they are."""
    text = json.dumps(value, ensure_ascii=False)
    return cast(LiteralString, _BREAK.sub(lambda found: f"\\u{ord(found[0]):04x}", text))


def quoted(*texts: str) -> LiteralString:
    """The texts in quotes, such as "A"; "B"."""
    return "; ".join([as_json(text) for text in texts])


def on_one_line(text: str) -> str:
    """The text on one line, for a place with no quotes around it. It is not safe in a note."""
    return _BREAKS_IN_A_ROW.sub(" ", text)


def digits(number: int) -> LiteralString:
    """The number for a note."""
    return cast(LiteralString, str(number))
