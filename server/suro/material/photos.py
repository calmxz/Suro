"""A set of page photos becomes one PDF with a page for each photo, so all that follows is the same."""

import asyncio
import hashlib
import io

lazy from PIL import Image, ImageOps
lazy from PIL.JpegImagePlugin import JpegImageFile
lazy from pypdf import PdfWriter
lazy from pypdf.generic import DictionaryObject, NameObject, NumberObject, StreamObject

from suro.material import intake
from suro.material.intake import Refusal

PHOTO_LIMIT = 20
# The browser makes a photo at most 2000 pixels long.
SIDE_LIMIT = 2400
KINDS = ("JPEG", "PNG", "WEBP")
# The blocks of a JPEG that say only how to show it. Each other block can hold hidden data.
HARMLESS_BLOCKS = {"APP0", "APP14"}
# The kinds of color of a JPEG that go into the PDF unchanged, and their names there.
COLOR_SPACES = {"RGB": "/DeviceRGB", "L": "/DeviceGray"}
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
        _add_page(writer, *_jpeg_of(photo, number))
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def _add_page(writer: PdfWriter, jpeg: bytes, image: Image.Image) -> None:
    """Adds a page that shows only this JPEG, which goes into the PDF byte for byte."""
    width, height = (side * 72 / PIXELS_PER_INCH for side in image.size)
    page = writer.add_blank_page(width, height)
    picture = StreamObject()
    picture.set_data(jpeg)
    picture.update(
        {
            NameObject("/Type"): NameObject("/XObject"),
            NameObject("/Subtype"): NameObject("/Image"),
            NameObject("/Width"): NumberObject(image.width),
            NameObject("/Height"): NumberObject(image.height),
            NameObject("/ColorSpace"): NameObject(COLOR_SPACES[image.mode]),
            NameObject("/BitsPerComponent"): NumberObject(8),
            NameObject("/Filter"): NameObject("/DCTDecode"),
        }
    )
    contents = StreamObject()
    contents.set_data(b"q %.3f 0 0 %.3f 0 0 cm /Photo Do Q" % (width, height))
    pictures = DictionaryObject({NameObject("/Photo"): writer._add_object(picture)})
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/XObject"): pictures})
    page[NameObject("/Contents")] = writer._add_object(contents)


def _has_hidden_data(image: Image.Image) -> bool:
    return not isinstance(image, JpegImageFile) or any(
        name not in HARMLESS_BLOCKS and not data.startswith(b"ICC_PROFILE\0")
        for name, data in image.applist
    )


def _jpeg_of(photo: bytes, number: int) -> tuple[bytes, Image.Image]:
    """The photo as a JPEG that a PDF shows as it is. It raises Refusal."""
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
    try:
        image.load()
        # The browser of the learner sends such a photo. A PDF ignores the note that turns a photo,
        # and the hidden data of a phone can hold the place where the learner took it.
        if image.format == "JPEG" and image.mode in COLOR_SPACES and not _has_hidden_data(image):
            return photo, image
        turned = ImageOps.exif_transpose(image).convert("RGB")
        # Pillow writes the comment of the old photo into the new one.
        turned.info.clear()
        output = io.BytesIO()
        turned.save(output, "JPEG", quality=90)
    except Exception:  # noqa: BLE001
        # The file is cut off or broken.
        raise _no_photo(number) from None
    return output.getvalue(), turned
