import cv2
import numpy as np
import pytest
from service import SIZE_LIMIT, app
from starlette.testclient import TestClient


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def page(*lines: str) -> bytes:
    image = np.full((400, 1200, 3), 255, np.uint8)
    for number, line in enumerate(lines, 1):
        cv2.putText(image, line, (40, 90 * number), cv2.FONT_HERSHEY_SIMPLEX, 1.6, (0, 0, 0), 3)
    return cv2.imencode(".jpg", image)[1].tobytes()


def test_the_lines_of_a_page_come_in_order_with_a_high_confidence(client: TestClient) -> None:
    reply = client.post("/read", content=page("Cells make energy", "The year was 1898")).json()

    assert reply["text"].splitlines() == ["Cells make energy", "The year was 1898"]
    assert reply["confidence"] > 0.92


def test_each_line_comes_with_its_place_as_parts_of_the_image(client: TestClient) -> None:
    reply = client.post("/read", content=page("Cells make energy", "The year was 1898")).json()

    first, second = reply["boxes"]
    # The lines stand at 90 and 180 of 400 pixels, and start at 40 of 1200.
    assert first[1] < 90 / 400 < first[3] + 0.03
    assert second[1] < 180 / 400 < second[3] + 0.03
    assert first[3] <= second[1] + 0.03
    for left, top, right, bottom in (first, second):
        assert 0 <= left < 0.1 < right <= 1
        assert 0 <= top < bottom <= 1


def test_a_page_with_no_text_gives_no_text(client: TestClient) -> None:
    assert client.post("/read", content=page()).json() == {
        "text": "",
        "confidence": 0.0,
        "boxes": [],
    }


@pytest.mark.parametrize("body", [b"", b"Plain words, not an image."])
def test_a_body_that_is_no_image_is_refused(client: TestClient, body: bytes) -> None:
    assert client.post("/read", content=body).status_code == 400


def test_a_body_over_the_limit_is_refused(client: TestClient) -> None:
    assert client.post("/read", content=b"x" * (SIZE_LIMIT + 1)).status_code == 413
