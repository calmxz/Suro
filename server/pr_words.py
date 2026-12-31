"""Counts the words of a pull request text that show, and fails above the limit.

Run it in server/, before you post the text: uv run pr_words.py <file>

Diagrams, comments, the collapsed block, tags, and the address of a picture with no text do not count.
The limit is in docs/agents/pull-request.md.
"""

import re
import sys
from pathlib import Path

LIMIT = 300
DIAGRAM = re.compile(r"```mermaid.*?```|<!--.*?-->", re.DOTALL)
CODE = re.compile(r"`[^`\n]+`")
# A "<" before a space or a digit is a comparison, and no tag.
HIDDEN = re.compile(r"<details\b[^>]*>.*?</details>|</?[a-zA-Z][^>]*>|!\[\]\([^)]*\)", re.DOTALL)


def shown_words(body: str) -> int:
    """A piece with no letter and no digit, such as the border of a table, is no word."""
    # GitHub shows a tag or a placeholder in code, such as `<id>`, as text.
    text = CODE.sub(lambda code: re.sub("[<>]", " ", code[0]), DIAGRAM.sub(" ", body))
    shown = HIDDEN.sub(" ", text)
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
