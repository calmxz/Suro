"""The checks that a material passes before any storage, upload, or AI call."""

import asyncio
import io
import math
import re

from pypdf import PdfReader

SIZE_LIMIT = 25 * 1024 * 1024
WORDS_PER_PAGE = 500
# Anthropic's limit of PDF pages in one request. Suro's own page limit is not enforced yet.
API_PAGE_LIMIT = 600


class Refusal(Exception):
    def __init__(self, problem: tuple[int, str]) -> None:
        self.status, self.message = problem
        super().__init__(self.message)


TOO_LARGE_FILE = (413, "This file is larger than 25 MB. Choose a file of 25 MB or less.")
TOO_LONG_TEXT = (413, "This text is larger than 25 MB. Paste a shorter text.")
NOT_A_PDF = (
    400,
    "This file is not a PDF that Suro can open. Choose a PDF file, or paste the text.",
)
ENCRYPTED = (
    400,
    "This PDF has a password or encryption. Save a copy without them, then choose that copy.",
)
NO_PAGES = (400, "This PDF has no pages. Choose a PDF that has pages.")
TOO_MANY_PAGES = (413, "This material is too long for Suro. Give a shorter part of it.")
EMPTY_TEXT = (400, "The text is empty. Paste the text of your material.")
BROKEN_TEXT = (400, "This text has characters that are not valid text. Paste it again.")


def _pdf_pages(data: bytes) -> int:
    # Anthropic reads a PDF with a few bytes before its header too, and so does pypdf.
    if b"%PDF-" not in data[:1024]:
        raise Refusal(NOT_A_PDF)
    try:
        reader = PdfReader(io.BytesIO(data))
        # The API accepts no encrypted PDF, even one that opens with an empty password.
        if reader.is_encrypted:
            raise Refusal(ENCRYPTED)
        pages = len(reader.pages)
    except Refusal:
        raise
    except Exception:  # noqa: BLE001
        # A broken or hostile file gets a refusal, not a server error.
        raise Refusal(NOT_A_PDF) from None
    if pages == 0:
        raise Refusal(NO_PAGES)
    if pages > API_PAGE_LIMIT:
        raise Refusal(TOO_MANY_PAGES)
    return pages


async def pdf_pages(data: bytes) -> int:
    """The page count of a PDF. It raises Refusal."""
    if len(data) > SIZE_LIMIT:
        raise Refusal(TOO_LARGE_FILE)
    # Reading a PDF is slow work for the processor, so it runs off the event loop.
    return await asyncio.to_thread(_pdf_pages, data)


def text_pages(text: str) -> int:
    """The page count of a pasted text. It raises Refusal."""
    try:
        size = len(text.encode())
    except UnicodeEncodeError:
        raise Refusal(BROKEN_TEXT) from None
    if size > SIZE_LIMIT:
        raise Refusal(TOO_LONG_TEXT)
    words = len(text.split())
    if words == 0:
        raise Refusal(EMPTY_TEXT)
    return math.ceil(words / WORDS_PER_PAGE)


def text_pages_of(text: str) -> list[str]:
    """The pages of a pasted text: each starts at a word, and has 500 words."""
    starts = [m.start() for m in re.finditer(r"\S+", text)][::WORDS_PER_PAGE]
    return [text[start:end] for start, end in zip(starts, [*starts[1:], len(text)], strict=True)]


def marked_pages(pages: list[str], before_first: str = "") -> str:
    """The pages with a line [Page N] before each, so that the model can name pages."""
    marked = before_first
    for number, page in enumerate(pages, 1):
        before = "" if marked == "" or marked.endswith("\n") else "\n"
        marked += f"{before}[Page {number}]\n{page}"
    return marked


def with_page_markers(text: str, left_out: set[int] | None = None) -> str:
    """The text with a line [Page N] before each 500 words, and no text on a left-out page."""
    pages = text_pages_of(text)
    before_first = text[: len(text) - sum(map(len, pages))]
    left_out = left_out or set()
    return marked_pages(
        ["" if n in left_out else page for n, page in enumerate(pages, 1)], before_first
    )
