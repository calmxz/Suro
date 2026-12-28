"""A set of page photos becomes one PDF with a page for each photo, so all that follows is the same."""

import asyncio
import hashlib
import io

lazy from PIL import Image
lazy from pypdf import PdfWriter

from suro.material import intake
from suro.material.intake import Refusal

PHOTO_LIMIT = 20
# The browser makes a photo at most 2000 pixels long.
SIDE_LIMIT = 2400
KINDS = ("JPEG", "PNG", "WEBP")
# It gives a photo of a page about the size of the paper.
PIXELS_PER_INCH = 180

TOO_MANY = (413, "You gave more than 20 photos. Give Suro 20 photos or fewer.")
TOO_LARGE = (413, "These photos are larger than 25 MB together. Give Suro fewer photos.")


def _no_photo(number: int) -> Refusal:
    return Refusal(
        (400, f"Photo {number} is not a photo that Suro can open. Use a JPG, PNG, or WebP photo.")
    )


def fingerprint_of(photos: list[bytes]) -> str:
    """The mark by which Suro recognizes the same photos in the same order."""
    digests = b"".join(hashlib.sha256(photo).digest() for photo in photos)
    return f"photos:{hashlib.sha256(digests).hexdigest()}"


def is_set(fingerprint: str | None) -> bool:
    """Whether the material with this mark is a set of photos."""
    return fingerprint is not None and fingerprint.startswith("photos:")


async def pdf_of(photos: list[bytes]) -> bytes:
    """The PDF of the photos. It raises Refusal."""
    if len(photos) > PHOTO_LIMIT:
        raise Refusal(TOO_MANY)
    if sum(map(len, photos)) > intake.SIZE_LIMIT:
        raise Refusal(TOO_LARGE)
    return await asyncio.to_thread(_pdf_of, photos)


def _pdf_of(photos: list[bytes]) -> bytes:
    writer = PdfWriter()
    # One photo at a time, because an open photo needs up to 17 MB.
    for number, photo in enumerate(photos, 1):
        writer.append(io.BytesIO(_page_of(photo, number)))
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def _page_of(photo: bytes, number: int) -> bytes:
    try:
        # It reads only the header, so an oversized photo is refused before its pixels are read.
        image = Image.open(io.BytesIO(photo), formats=KINDS)
        size = image.size
    except Exception:  # noqa: BLE001
        raise _no_photo(number) from None
    if max(size) > SIDE_LIMIT:
        raise Refusal(
            (413, f"Photo {number} is too large. Make it {SIDE_LIMIT} pixels long or less.")
        )
    output = io.BytesIO()
    try:
        image.convert("RGB").save(output, "PDF", resolution=PIXELS_PER_INCH, quality=90)
    except Exception:  # noqa: BLE001
        # The file is cut off or broken.
        raise _no_photo(number) from None
    return output.getvalue()
