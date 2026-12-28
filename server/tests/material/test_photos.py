"""A set of page photos becomes one material, with one page for each photo."""

import io

import httpx
import pytest
from PIL import Image
from pypdf import PdfReader

from suro.material import photos
from tests.support import ScriptedAi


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
