"""OCR reads the text of each page that code cannot read well: see ADR 0031."""

import logging
import time
from dataclasses import dataclass, field
from datetime import timedelta

from suro.material.page_images import page_images
from suro.material.text_layer import FEW_CHARACTERS, PageText, clean
from suro.outside import Ocr, OcrPage
from suro.replies import MaterialTooLong

log = logging.getLogger(__name__)

# The most pages of one material that go to the OCR.
PAGE_LIMIT = 50
# In a test on 2026-12-28, each page that people read easily got 0.946 or more, and each page that
# was too blurry for the OCR 0.908 or less.
SURE = 0.92
# After this many failures in a row, the OCR is down, and the other pages do not wait for it.
MOST_FAILURES = 2
# The other pages go on without the OCR after this time.
OCR_TIME_LIMIT = timedelta(minutes=30)


@dataclass
class OcrResult:
    pages: list[PageText]
    # The pages that Suro sent, and how long the OCR took for all of them.
    sent: int = 0
    seconds: float = 0
    _failures: int = field(default=0, repr=False)

    def gives_up(self) -> bool:
        return self._failures >= MOST_FAILURES or self.seconds >= OCR_TIME_LIMIT.total_seconds()


async def read_scans(ocr: Ocr, data: bytes, pages: list[PageText]) -> OcrResult:
    """The pages, with the text of the OCR for each one that needs it.

    A page whose OCR failed or is not sure has no text, and the model reads it alone. It raises
    MaterialTooLong.
    """
    result = OcrResult(list(pages))
    numbers = [number for number, page in enumerate(pages, 1) if page.needs_ocr]
    unreadable = [n for n in numbers if pages[n - 1].unreadable_reason is not None]
    if len(unreadable) > PAGE_LIMIT:
        raise MaterialTooLong(f"{len(unreadable)} pages need the OCR")
    # A scan with a text of its own can go on without the OCR, so the other pages come first.
    others = [n for n in numbers if pages[n - 1].unreadable_reason is None]
    for number in sorted([*unreadable, *others[: PAGE_LIMIT - len(unreadable)]]):
        try:
            [image] = await page_images(data, [number])
        except Exception:
            log.warning("Code could not draw page %d of a PDF.", number, exc_info=True)
            # Without a picture, only the learner knows about an unreadable page. The text of a
            # scan is not sure enough to check the model.
            if pages[number - 1].unreadable_reason is None:
                result.pages[number - 1] = _page(None)
            continue
        read = None if result.gives_up() else await _read(ocr, image, number, result)
        result.pages[number - 1] = _page(read)
    return result


async def _read(ocr: Ocr, image: bytes, number: int, result: OcrResult) -> OcrPage | None:
    result.sent += 1
    start = time.perf_counter()
    try:
        read = await ocr.read(image)
        result._failures = 0
        return read
    except Exception:
        log.warning("The OCR of page %d failed.", number, exc_info=True)
        result._failures += 1
        return None
    finally:
        result.seconds += time.perf_counter() - start


def _page(read: OcrPage | None) -> PageText:
    alone = PageText("", read_from="picture")
    if read is None:
        return alone
    text = clean(read.text)
    if sum(c.isalnum() for c in text) < FEW_CHARACTERS:
        # A diagram, or a photo that nobody can read. Only the learner knows.
        return PageText(text, "picture", read_from="ocr")
    if read.confidence < SURE:
        return alone
    return PageText(text, read_from="ocr", boxes=read.boxes)
