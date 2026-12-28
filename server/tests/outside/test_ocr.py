"""The client of the OCR service, against a stand-in for the network."""

import httpx
import pytest

from suro.outside import OcrPage, ocr


@pytest.fixture
def requests(monkeypatch: pytest.MonkeyPatch) -> list[httpx.Request]:
    """Answers each request, and keeps it. An empty image makes the service fail."""
    kept: list[httpx.Request] = []

    def reply(request: httpx.Request) -> httpx.Response:
        kept.append(request)
        if request.content == b"":
            return httpx.Response(500)
        return httpx.Response(200, json={"text": "Cells", "confidence": 0.99})

    real = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **options: real(transport=httpx.MockTransport(reply), **options),
    )
    return kept


async def test_on_this_computer_the_image_goes_out_with_no_token(
    requests: list[httpx.Request],
) -> None:
    page = await ocr.OcrService("http://127.0.0.1:8050/", signed=False).read(b"image")

    assert page == OcrPage("Cells", 0.99)
    [request] = requests
    assert (str(request.url), request.content) == ("http://127.0.0.1:8050/read", b"image")
    assert "authorization" not in request.headers


async def test_online_the_request_proves_which_service_account_asks(
    requests: list[httpx.Request], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ocr.id_token, "fetch_id_token", lambda _, audience: f"token for {audience}")

    await ocr.OcrService("https://ocr.suro.test", signed=True).read(b"image")

    assert requests[0].headers["authorization"] == "Bearer token for https://ocr.suro.test"


async def test_an_error_of_the_service_raises(requests: list[httpx.Request]) -> None:
    with pytest.raises(httpx.HTTPStatusError):
        await ocr.OcrService("http://127.0.0.1:8050", signed=False).read(b"")
