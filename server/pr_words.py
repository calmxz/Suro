"""Counts the words of a pull request text that show, and fails above the limit.

Run it in server/, before you post the text: uv run pr_words.py <file>

Diagrams, comments, the collapsed block, tags, and the address of a picture with no text do not count.
The limit is in docs/agents/pull-request.md.
"""

import re
import sys
from pathlib import Path

LIMIT = 300
# One pattern, because the one that starts first wins: a comment mark in code is text, and so is a
# backtick in a comment.
CODE_OR_COMMENT = re.compile(
    r"^ {0,3}(?P<fence>`{3,}|~{3,})(?P<language>[^\n]*)\n(?P<block>.*?)(?:^ {0,3}(?P=fence)|\Z)"
    r"|(?P<inline>`[^`\n]+`)"
    r"|<!--.*?-->",
    re.DOTALL | re.MULTILINE,
)
# A tag as GitHub reads it, or else "a <b, and c -> d" would hide words. It has no empty line.
SPACE = r"(?:(?!\n[ \t]*\n)\s)"
VALUE = r"""(?:"[^"]*"|'[^']*'|[^\s"'=<>`]+)"""
ATTRIBUTE = rf"{SPACE}+[a-zA-Z_:][\w.:-]*(?:{SPACE}*={SPACE}*{VALUE})?"
TAG = rf"</?[a-zA-Z][a-zA-Z0-9-]*(?:{ATTRIBUTE})*{SPACE}*/?>"
HIDDEN = re.compile(rf"<details\b[^>]*>.*?</details>|{TAG}|!\[\]\([^)]*\)", re.DOTALL)


def _without_marks(found: re.Match[str]) -> str:
    """GitHub shows a tag or a placeholder in code, such as `<id>`, as text."""
    if (found["language"] or "").strip() == "mermaid":
        return " "
    return re.sub("[<>]", " ", found["block"] or found["inline"] or " ")


def shown_words(body: str) -> int:
    """A piece with no letter and no digit, such as the border of a table, is no word."""
    # A bar parts the cells of a table, also with no space around it.
    shown = HIDDEN.sub(" ", CODE_OR_COMMENT.sub(_without_marks, body)).replace("|", " ")
    return sum(any(c.isalnum() for c in piece) for piece in shown.split())


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    count = shown_words(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
    if count > LIMIT:
        print(f"[ERROR] {count} words show, and the limit is {LIMIT}. Shorten the text.")
        return 1
    print(f"[OK] {count} words show, and the limit is {LIMIT}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
