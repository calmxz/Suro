"""The text layer: the text of each page, read by code, and whether Suro can read the page."""

import asyncio
import io
import logging
import unicodedata
from dataclasses import dataclass
from typing import Any, Literal

from pypdf import PageObject, PdfReader, PdfWriter
from pypdf.generic import ContentStream, DictionaryObject, NameObject

from suro import intake

log = logging.getLogger(__name__)

Reason = Literal["picture", "broken_text"]

# A page with a picture and fewer letters or digits than this is a scan, a photo, or a drawing.
FEW_CHARACTERS = 20
# The operators that paint a path or a shading: a drawing.
PAINTING = {b"S", b"s", b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*", b"sh"}


@dataclass(frozen=True)
class PageText:
    text: str
    unreadable_reason: Reason | None = None

    @property
    def readable(self) -> bool:
        """Suro can read the page, and it is not empty."""
        return self.unreadable_reason is None and self.text.strip() != ""


def clean(text: str) -> str:
    """The text without NUL, which Postgres refuses, and with each lone surrogate replaced."""
    text = text.replace("\x00", "")
    return text.encode("utf-16", "surrogatepass").decode("utf-16", "replace")


def text_layer_of_text(text: str) -> list[PageText]:
    """A pasted text is its own text layer, cut into the pages that the model sees."""
    return [PageText(clean(page)) for page in intake.text_pages_of(text)]


async def text_layer_of_pdf(data: bytes) -> list[PageText]:
    # Reading a PDF is slow work for the processor, so it runs off the event loop.
    return await asyncio.to_thread(_text_layer_of_pdf, data)


def _text_layer_of_pdf(data: bytes) -> list[PageText]:
    reader = PdfReader(io.BytesIO(data))
    pages = []
    for number, page in enumerate(reader.pages, 1):
        try:
            text = clean(page.extract_text())
            pages.append(PageText(text, _reason(text, page, reader)))
        except Exception:
            # One broken page does not stop the others.
            log.warning("Code could not read page %d of a PDF.", number, exc_info=True)
            pages.append(PageText("", "broken_text"))
    return pages


async def blanked_pdf(data: bytes, unreadable: set[int]) -> bytes:
    """The PDF with a blank page of the same size in place of each unreadable page."""
    return await asyncio.to_thread(
        _pdf_of, data, [(n, n not in unreadable) for n in _numbers(data)]
    )


async def cut_pdf(data: bytes, numbers: list[int]) -> bytes:
    """A PDF of only these pages, in this order."""
    return await asyncio.to_thread(_pdf_of, data, [(n, True) for n in numbers])


def _numbers(data: bytes) -> range:
    return range(1, len(PdfReader(io.BytesIO(data)).pages) + 1)


def _pdf_of(data: bytes, pages: list[tuple[int, bool]]) -> bytes:
    # A new file, and not a copy with pages taken out: a copy keeps what it shares with them.
    reader = PdfReader(io.BytesIO(data))
    writer = PdfWriter()
    for number, keep in pages:
        page = reader.pages[number - 1]
        if keep:
            _drop_unused_xobjects(page, reader, set())
            # A link or a thread can point to a left-out page, and would bring it along.
            writer.add_page(page, excluded_keys=["/Annots", "/B"])
        else:
            writer.add_blank_page(width=page.mediabox.width, height=page.mediabox.height)
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def _drop_unused_xobjects(owner: Any, reader: PdfReader, seen: set[int]) -> None:
    """Gives a page or a form its own resources, with only the images and forms that it shows.

    Pages often share one set of resources, so a kept page would bring along the image of a
    page that the learner left out.
    """
    resources = _resolved(owner.get("/Resources"))
    if resources is None or "/XObject" not in resources:
        return
    contents = (
        owner.get_contents() if isinstance(owner, PageObject) else ContentStream(owner, reader)
    )
    used = set() if contents is None else {o[0] for o, op in contents.operations if op == b"Do"}
    xobjects = _resolved(resources["/XObject"])
    kept = DictionaryObject({NameObject(n): xobjects.raw_get(n) for n in used if n in xobjects})
    own = DictionaryObject(resources)
    own[NameObject("/XObject")] = kept
    owner[NameObject("/Resources")] = own
    for name in kept:
        form = _resolved(kept[name])
        if form.get("/Subtype") == "/Form" and id(form) not in seen:
            seen.add(id(form))
            _drop_unused_xobjects(form, reader, seen)


def _broken(character: str) -> bool:
    return character == "\ufffd" or unicodedata.category(character) in {"Co", "Cn", "Cc", "Cs"}


def _reason(text: str, page: PageObject, reader: PdfReader) -> Reason | None:
    characters = [c for c in text if not c.isspace()]
    if 2 * sum(map(_broken, characters)) > len(characters):
        return "broken_text"
    # Only a page with little text pays for the look at its pictures.
    if sum(c.isalnum() for c in characters) < FEW_CHARACTERS and _paints(page, reader):
        return "picture"
    return None


def _paints(page: PageObject, reader: PdfReader) -> bool:
    """Whether the page shows an image or a drawing, also inside a form."""
    contents = page.get_contents()
    if contents is None:
        return False
    return _shows_something(contents, page.get("/Resources"), reader, set())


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
