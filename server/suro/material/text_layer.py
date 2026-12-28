"""The text layer: the text of each page, read by code, and whether Suro can read the page."""

import asyncio
import io
import logging
import unicodedata
from collections import Counter
from dataclasses import dataclass
from typing import Any, Literal

lazy from pypdf import PageObject, PdfReader, PdfWriter
lazy from pypdf.generic import ArrayObject, ContentStream, DictionaryObject, NameObject

from suro.material import intake

log = logging.getLogger(__name__)

Reason = Literal["picture", "broken_text"]
# Code read the text, or the OCR did. A "picture" has no text that can check the model.
ReadFrom = Literal["text", "ocr", "picture"]

# A page with a picture and fewer letters or digits than this is a scan, a photo, or a drawing.
FEW_CHARACTERS = 20
# The operators that write a text.
WRITING = {b"Tj", b"TJ", b"'", b'"'}
# The mode of a text that nobody sees, such as the one that a scanner puts over its picture.
INVISIBLE = 3
# The operators that paint a path or a shading: a drawing.
PAINTING = {b"S", b"s", b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*", b"sh"}
# The flag of an annotation that is not shown.
HIDDEN = 2


@dataclass(frozen=True)
class PageText:
    text: str
    unreadable_reason: Reason | None = None
    read_from: ReadFrom = "text"
    # A picture with the hidden text of a scanner, which is often poor.
    hidden_text: bool = False

    @property
    def readable(self) -> bool:
        """Suro can read the page, and it is not empty."""
        return self.unreadable_reason is None and (
            self.read_from == "picture" or self.text.strip() != ""
        )

    @property
    def needs_ocr(self) -> bool:
        return self.unreadable_reason is not None or self.hidden_text


def clean(text: str) -> str:
    """The text without NUL, which Postgres refuses, and with each lone surrogate replaced."""
    text = text.replace("\x00", "")
    return text.encode("utf-16", "surrogatepass").decode("utf-16", "replace")


async def text_layer_of_text(text: str) -> list[PageText]:
    """A pasted text is its own text layer, cut into the pages that the model sees."""
    return await asyncio.to_thread(_text_layer_of_text, text)


def _text_layer_of_text(text: str) -> list[PageText]:
    return [
        PageText(clean(page), "broken_text" if _mostly_broken(page) else None)
        for page in intake.text_pages_of(text)
    ]


async def text_layer_of_pdf(data: bytes) -> list[PageText]:
    # Reading a PDF is slow work for the processor, so it runs off the event loop.
    return await asyncio.to_thread(_text_layer_of_pdf, data)


def _text_layer_of_pdf(data: bytes) -> list[PageText]:
    reader = PdfReader(io.BytesIO(data))
    pages = []
    for number, page in enumerate(reader.pages, 1):
        try:
            # The reason sees the text before it is cleaned for the database.
            text = page.extract_text()
            reason = _reason(text, page, reader)
            hidden = reason is None and _has_only_hidden_text(page, reader)
            pages.append(PageText(clean(text), reason, hidden_text=hidden))
        except Exception:
            # One broken page does not stop the others.
            log.warning("Code could not read page %d of a PDF.", number, exc_info=True)
            pages.append(PageText("", "broken_text"))
    return pages


async def blanked_pdf(data: bytes, unreadable: set[int]) -> bytes:
    """The PDF with each unreadable page blank, at its size and in its place."""
    return await asyncio.to_thread(_blanked_pdf, data, unreadable)


def _blanked_pdf(data: bytes, unreadable: set[int]) -> bytes:
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(data)))
    for number in unreadable:
        page = writer.pages[number - 1]
        # New objects: the old ones can belong to a page that the learner keeps.
        page[NameObject("/Contents")] = ArrayObject()
        page[NameObject("/Resources")] = DictionaryObject()
        for key in ("/Annots", "/AA", "/B", "/Thumb"):
            page.pop(key, None)
    return _written(writer)


async def cut_pdf(data: bytes, numbers: list[int]) -> bytes:
    """A PDF of only these pages, in this order."""
    return await asyncio.to_thread(_cut_pdf, data, numbers)


def _cut_pdf(data: bytes, numbers: list[int]) -> bytes:
    reader = PdfReader(io.BytesIO(data))
    writer = PdfWriter()
    for number in numbers:
        writer.add_page(reader.pages[number - 1])
    return _written(writer)


def _written(writer: PdfWriter) -> bytes:
    writer.compress_identical_objects(remove_duplicates=False, remove_unreferenced=True)
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def _broken(character: str) -> bool:
    return character == "\ufffd" or unicodedata.category(character) in {"Co", "Cn", "Cc", "Cs"}


def _mostly_broken(text: str) -> bool:
    counts = {c: n for c, n in Counter(text).items() if not c.isspace()}
    broken = sum(n for c, n in counts.items() if _broken(c))
    return 2 * broken > sum(counts.values())


def _reason(text: str, page: PageObject, reader: PdfReader) -> Reason | None:
    if _mostly_broken(text):
        return "broken_text"
    # Only a page with little text pays for the look at its pictures.
    letters = sum(c.isalnum() for c in text)
    if letters < FEW_CHARACTERS and (_paints(page, reader) or _shows_an_annotation(page)):
        return "picture"
    return None


def _paints(page: PageObject, reader: PdfReader) -> bool:
    """Whether the page shows an image or a drawing, also inside a form."""
    contents = page.get_contents()
    if contents is None:
        return False
    return _shows_something(contents, page.get("/Resources"), reader, set())


def _has_only_hidden_text(page: PageObject, reader: PdfReader) -> bool:
    """Whether the page shows something, and writes only text that nobody sees."""
    contents = page.get_contents()
    if contents is None:
        return False
    mode, outer, writes = 0, [], False
    for operands, operator in contents.operations:
        if operator == b"q":
            outer.append(mode)
        elif operator == b"Q" and outer:
            mode = outer.pop()
        elif operator == b"Tr" and operands:
            mode = operands[0]
        elif operator in WRITING:
            if mode != INVISIBLE:
                return False
            writes = True
    return writes and _paints(page, reader)


def _shows_an_annotation(page: PageObject) -> bool:
    """Whether the page shows an annotation with its own look, such as a stamp, a typed note,
    or a filled field. A link and a pop-up show no content, and a hidden one shows nothing."""
    try:
        annotations = list(_resolved(page.get("/Annots")) or [])
    except Exception:  # noqa: BLE001
        return False
    for reference in annotations:
        try:
            annotation = _resolved(reference)
            if (
                "/AP" in annotation
                and annotation.get("/Subtype") not in ("/Link", "/Popup")
                and not int(annotation.get("/F", 0)) & HIDDEN
            ):
                return True
        except Exception:  # noqa: BLE001, S112
            # A broken annotation does not stop the reading.
            continue
    return False


def _resolved(value: Any) -> Any:
    return value.get_object() if value is not None else None


def _shows_something(contents: Any, resources: Any, reader: PdfReader, seen: set[int]) -> bool:
    xobjects = _resolved(_resolved(resources).get("/XObject")) if resources is not None else None
    for operands, operator in contents.operations:
        if operator in PAINTING or operator == b"INLINE IMAGE":
            return True
        if operator != b"Do" or xobjects is None:
            continue
        xobject = _resolved(xobjects.get(operands[0]))
        if xobject is None:
            continue
        subtype = xobject.get("/Subtype")
        if subtype == "/Image":
            return True
        if subtype == "/Form" and id(xobject) not in seen:
            seen.add(id(xobject))
            form = ContentStream(xobject, reader)
            if _shows_something(form, xobject.get("/Resources", resources), reader, seen):
                return True
    return False
