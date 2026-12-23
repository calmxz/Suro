"""The name of a session. The learner types it to delete the session, so it stays plain."""

import unicodedata

NAME_LIMIT = 100
WORDS_OF_TEXT = 6
# More characters than a name can use, so that a text of 25 MB is not split into words.
ENOUGH = 1000


def one_line(name: str) -> str:
    """The name with no control character and no lone surrogate, and one space between words."""
    # Postgres refuses a NUL and a surrogate.
    plain = (" " if unicodedata.category(c) in {"Cc", "Cs"} else c for c in name)
    return " ".join("".join(plain).split())


def _short(name: str) -> str:
    return one_line(name)[:NAME_LIMIT].strip()


def of_file(file_name: str | None) -> str:
    """The first name of the session on a PDF: the name of its file."""
    # Some browsers send a whole path.
    name = (file_name or "").replace("\\", "/").rsplit("/", 1)[-1]
    if name.lower().endswith(".pdf"):
        name = name[: -len(".pdf")]
    return _short(name) or "PDF"


def of_text(text: str) -> str:
    """The first name of the session on a pasted text: its first words."""
    return _short(" ".join(one_line(text.lstrip()[:ENOUGH]).split()[:WORDS_OF_TEXT])) or "Text"


def of_split(name: str) -> str | None:
    """The name from the split, or None if the model gave no name."""
    return _short(name) or None
