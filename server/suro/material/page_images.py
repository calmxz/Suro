"""A page of a PDF as an image, for the OCR and for the judge."""

import asyncio
import io
import threading

lazy import pypdfium2

# The longest side in pixels, as the browser makes a photo.
LONGEST_SIDE = 2000
# PDFium is not safe in two threads at once.
_one_at_a_time = threading.Lock()


async def page_images(data: bytes, numbers: list[int]) -> list[bytes]:
    """A JPEG of each of these pages, in this order."""
    return await asyncio.to_thread(_page_images, data, numbers)


def _page_images(data: bytes, numbers: list[int]) -> list[bytes]:
    with _one_at_a_time, pypdfium2.PdfDocument(data) as document:
        return [_jpeg(document, number) for number in numbers]


def _jpeg(document: pypdfium2.PdfDocument, number: int) -> bytes:
    page = document[number - 1]
    bitmap = page.render(scale=LONGEST_SIDE / max(page.get_size()))
    output = io.BytesIO()
    bitmap.to_pil().convert("RGB").save(output, "JPEG", quality=85)
    bitmap.close()
    page.close()
    return output.getvalue()
