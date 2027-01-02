"""What a page of a PDF looks like: which pages are scans, and a page as an image."""

import asyncio
import contextlib
import io
import threading

lazy import pypdfium2
lazy import pypdfium2.raw as pdfium
lazy from PIL import Image

from suro.outside import Box

# The longest side in pixels, as the browser makes a photo.
LONGEST_SIDE = 2000
# A picture that covers this part of a page can be a scan of it.
MOST_OF_THE_PAGE = 0.6
# A scan can have a stamp or a footer that people see, such as the one of a scanner app or an archive.
# A slide with fewer letters over its picture counts as a scan too, and the OCR reads it well.
LETTERS_OF_A_STAMP = 150
# PDFium is not safe in two threads at once.
_one_at_a_time = threading.Lock()


def opens_every_page(data: bytes, page_count: int) -> bool:
    """Whether PDFium finds so many pages and can load each. It is slow work for the processor."""
    try:
        with _one_at_a_time, pypdfium2.PdfDocument(data) as document:
            if len(document) != page_count:
                return False
            for page in document:
                page.close()
    except pypdfium2.PdfiumError:
        return False
    return True


def scanned_pages(data: bytes) -> set[int]:
    """The pages that are a picture of a page. It is slow work for the processor."""
    with _one_at_a_time, pypdfium2.PdfDocument(data) as document:
        scans = set()
        for index in range(len(document)):
            # One damaged page does not stop the search on the others.
            with contextlib.suppress(pypdfium2.PdfiumError):
                page = document[index]
                if _is_scan(page):
                    scans.add(index + 1)
                page.close()
        return scans


def _is_scan(page: pypdfium2.PdfPage) -> bool:
    width, height = page.get_size()
    covered = 0.0
    images = list(page.get_objects(filter=[pdfium.FPDF_PAGEOBJ_IMAGE]))
    for image in images:
        left, bottom, right, top = image.get_bounds()
        covered += max(0, right - left) * max(0, top - bottom)
    if not images:
        return False
    seen, hidden = _letters(page)
    if covered >= MOST_OF_THE_PAGE * width * height:
        return seen < LETTERS_OF_A_STAMP
    # Some scanners cut a page into small pictures.
    return seen == 0 and hidden > 0


def _letters(page: pypdfium2.PdfPage) -> tuple[int, int]:
    """The letters and digits that people see, and the hidden ones. It stops when it saw enough."""
    seen = hidden = 0
    textpage = page.get_textpage()
    for item in page.get_objects(filter=[pdfium.FPDF_PAGEOBJ_TEXT], textpage=textpage):
        text = ""
        # An item with no text raises.
        with contextlib.suppress(pypdfium2.PdfiumError):
            text = item.extract()
        letters = sum(c.isalnum() for c in text)
        if pdfium.FPDFTextObj_GetTextRenderMode(item) == pdfium.FPDF_TEXTRENDERMODE_INVISIBLE:
            hidden += letters
        else:
            seen += letters
        if seen >= LETTERS_OF_A_STAMP:
            break
    textpage.close()
    return seen, hidden


async def page_images(data: bytes, numbers: list[int]) -> list[bytes]:
    """A JPEG of each of these pages, in this order."""
    return await asyncio.to_thread(_page_images, data, numbers)


def _page_images(data: bytes, numbers: list[int]) -> list[bytes]:
    with _one_at_a_time, pypdfium2.PdfDocument(data) as document:
        # PDFium draws the filled fields of a form only after this. A broken form does not stop it.
        with contextlib.suppress(pypdfium2.PdfiumError):
            document.init_forms()
        return [_jpeg(document, number) for number in numbers]


def _jpeg(document: pypdfium2.PdfDocument, number: int) -> bytes:
    page = document[number - 1]
    bitmap = page.render(scale=LONGEST_SIDE / max(page.get_size()))
    output = io.BytesIO()
    bitmap.to_pil().convert("RGB").save(output, "JPEG", quality=85)
    bitmap.close()
    page.close()
    return output.getvalue()


def part_of(image: bytes, box: Box) -> bytes:
    """A JPEG of this place on the image, with some lines around it."""
    page = Image.open(io.BytesIO(image))
    left, right = box[0] * page.width, box[2] * page.width
    top, bottom = box[1] * page.height, box[3] * page.height
    # About two lines, and less around a very large one, which would bring the whole page.
    margin = min(max(2 * (bottom - top), LONGEST_SIDE / 50), LONGEST_SIDE / 10)
    part = page.crop(
        (
            max(0, int(left - margin)),
            max(0, int(top - margin)),
            min(page.width, int(right + margin)),
            min(page.height, int(bottom + margin)),
        )
    )
    output = io.BytesIO()
    part.save(output, "JPEG", quality=85)
    return output.getvalue()
