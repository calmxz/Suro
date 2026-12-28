"""A set of page photos becomes one material, with one page for each photo."""

import io
from typing import cast

import httpx
import pytest
from PIL import Image
from pypdf import PdfReader
from sqlalchemy import select

from suro.database import Database
from suro.material import photos
from suro.material.page_images import page_images
from suro.models import Material
from suro.outside.storage import LocalStorage
from tests.support import ScriptedAi

SECRET = b"Quezon City"


def photo(color: str = "white", size: tuple[int, int] = (300, 400), kind: str = "JPEG") -> bytes:
    output = io.BytesIO()
    Image.new("RGB", size, color).save(output, kind)
    return output.getvalue()


async def give(client: httpx.AsyncClient, *files: bytes) -> httpx.Response:
    parts = [("files", (f"IMG_{n}.jpg", data, "image/jpeg")) for n, data in enumerate(files)]
    return await client.post("/api/materials/photos", files=parts)


async def test_each_photo_is_a_page_in_the_order_of_the_learner(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    given = await give(client, photo("red"), photo("lime", kind="PNG"), photo("blue", kind="WEBP"))

    assert given.status_code == 202
    await client.post(
        f"/api/materials/{given.json()['id']}/continue", json={"use_as_pictures": True}
    )
    [(_, sent, media_type)] = ai.uploads
    assert media_type == "application/pdf"
    pages = PdfReader(io.BytesIO(sent)).pages
    shown = [Image.open(io.BytesIO(p.images[0].data or b"")).convert("RGB") for p in pages]
    middles = [image.resize((1, 1)).tobytes() for image in shown]
    assert [middle.index(max(middle)) for middle in middles] == [0, 1, 2]


async def test_the_same_photos_again_continue_the_session_and_another_order_is_new(
    client: httpx.AsyncClient,
) -> None:
    red, blue = photo("red"), photo("blue")
    first = (await give(client, red, blue)).json()
    again = (await give(client, red, blue)).json()
    other = (await give(client, blue, red)).json()

    assert again == {"id": first["id"], "given_before": True}
    assert other["given_before"] is False


@pytest.mark.parametrize(
    ("files", "status", "words"),
    [
        ([photo()] * (photos.PHOTO_LIMIT + 1), 413, "more than 20 photos"),
        ([photo(), b"Plain words."], 400, "Photo 2 is not"),
        ([photo(kind="GIF")], 400, "Photo 1 is not"),
        ([photo()[:200]], 400, "Photo 1 is not"),
        ([photo(size=(photos.SIDE_LIMIT + 1, 10))], 413, "Photo 1 is too large"),
    ],
    ids=["too many", "no image", "another type", "cut off", "oversized"],
)
async def test_a_set_that_breaks_a_limit_is_refused_with_the_problem(
    client: httpx.AsyncClient, ai: ScriptedAi, files: list[bytes], status: int, words: str
) -> None:
    response = await give(client, *files)

    assert response.status_code == status
    assert words in response.json()["detail"]
    assert (await client.get("/api/materials")).json() == []
    assert ai.uploads == []


async def uploaded_pdf(client: httpx.AsyncClient, ai: ScriptedAi, *files: bytes) -> bytes:
    material_id = (await give(client, *files)).json()["id"]
    await client.post(f"/api/materials/{material_id}/continue", json={"use_as_pictures": True})
    return ai.uploads[0][1]


async def test_a_jpeg_goes_into_the_pdf_byte_for_byte(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    color, gray = photo("red"), io.BytesIO()
    Image.new("L", (300, 400), 90).save(gray, "JPEG")

    sent = await uploaded_pdf(client, ai, color, gray.getvalue())

    assert color in sent
    assert gray.getvalue() in sent
    for page in PdfReader(io.BytesIO(sent)).pages:
        assert page.mediabox.width / page.mediabox.height == pytest.approx(300 / 400)


async def test_a_sideways_photo_is_turned_and_loses_its_hidden_data(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    # A phone saves an upright page as a wide photo, with a note to turn it by 90 degrees.
    wide = Image.new("RGB", (400, 300), "white")
    wide.paste("red", (0, 0, 100, 300))
    exif = Image.Exif()
    exif[0x0112] = 6
    exif[0x010F] = "SecretPhone"
    output = io.BytesIO()
    wide.save(output, "JPEG", exif=exif)

    sent = await uploaded_pdf(client, ai, output.getvalue())

    [page] = PdfReader(io.BytesIO(sent)).pages
    assert page.mediabox.height > page.mediabox.width
    shown = Image.open(io.BytesIO(page.images[0].data or b"")).convert("RGB")
    red, green, _ = cast("tuple[int, int, int]", shown.getpixel((150, 20)))
    assert (red > 200, green < 100) == (True, True)
    assert b"SecretPhone" not in sent


async def test_a_print_jpeg_with_four_inks_keeps_its_colors(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    output = io.BytesIO()
    Image.new("CMYK", (300, 400), (0, 255, 255, 0)).save(output, "JPEG")

    sent = await uploaded_pdf(client, ai, output.getvalue())

    [image] = await page_images(sent, [1])
    red, green, _ = cast("tuple[int, int, int]", Image.open(io.BytesIO(image)).getpixel((500, 500)))
    assert (red > 200, green < 100) == (True, True)


def with_segment(jpeg: bytes, marker: int, data: bytes) -> bytes:
    """The JPEG with one more segment after its first two bytes."""
    segment = bytes([0xFF, marker]) + (len(data) + 2).to_bytes(2) + data
    return jpeg[:2] + segment + jpeg[2:]


def iptc_city(city: bytes) -> bytes:
    """A Photoshop block whose IPTC record 2:90 holds a city."""
    record = b"\x1c\x02\x5a" + len(city).to_bytes(2) + city
    padding = b"\x00" * (len(record) % 2)
    return b"Photoshop 3.0\x008BIM\x04\x04\x00\x00" + len(record).to_bytes(4) + record + padding


@pytest.mark.parametrize(
    ("marker", "data"),
    [(0xED, iptc_city(SECRET)), (0xFE, b"Taken in " + SECRET)],
    ids=["IPTC", "comment"],
)
async def test_the_hidden_data_of_a_photo_does_not_reach_the_pdf(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    storage: LocalStorage,
    marker: int,
    data: bytes,
) -> None:
    sent = await uploaded_pdf(client, ai, with_segment(photo(), marker, data))

    async with empty_database.transaction() as db:
        copy_path = (await db.scalars(select(Material.copy_path))).one()
    assert copy_path is not None
    in_copy, in_upload = SECRET in await storage.load(copy_path), SECRET in sent
    assert (in_copy, in_upload) == (False, False)
