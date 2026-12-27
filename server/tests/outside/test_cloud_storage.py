"""The bucket adapter, on the real client library, with Google replaced by a dictionary."""

import io
import json
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

import pytest
import requests
from google.auth.credentials import AnonymousCredentials
from google.cloud import storage
from urllib3 import HTTPResponse

from suro.outside.storage import CloudStorage


class FakeGoogle:
    """The files of one bucket, behind the interface of `requests.Session`."""

    is_mtls = False

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.preconditions: list[str] = []
        # The replies to this many uploads get lost after Google has saved the file.
        self.loses = 0

    def request(self, method: str, url: str, data: Any = None, **_: object) -> requests.Response:
        response = self.answer(method, url, data)
        response.request = requests.Request(method, url).prepare()
        return response

    def answer(self, method: str, url: str, data: Any) -> requests.Response:
        address = urlsplit(url)
        name = unquote(address.path.rpartition("/o/")[2])
        if method == "POST":
            _, about, content = data.split(b"\r\n\r\n", 2)
            name = json.loads(about.split(b"\r\n")[0])["name"]
            self.preconditions += parse_qs(address.query).get("ifGenerationMatch", [])
            if name in self.files:
                return answer(412, b"{}")
            self.files[name] = content.rsplit(b"\r\n--", 1)[0]
            if self.loses > 0:
                self.loses -= 1
                return answer(503, b"{}")
            return answer(200, json.dumps({"name": name}).encode())
        if name not in self.files:
            return answer(404, b"{}")
        if method == "DELETE":
            del self.files[name]
            return answer(204, b"")
        return answer(200, self.files[name])


def answer(status: int, content: bytes) -> requests.Response:
    response = requests.Response()
    response.status_code = status
    response.raw = HTTPResponse(io.BytesIO(content), preload_content=False)
    response.headers["Content-Type"] = "application/json"
    return response


@pytest.fixture
def google() -> FakeGoogle:
    return FakeGoogle()


@pytest.fixture
def bucket(google: FakeGoogle) -> CloudStorage:
    client = storage.Client(project="p", credentials=AnonymousCredentials(), _http=google)
    return CloudStorage("suro-test", client)


async def test_a_saved_material_loads_again(bucket: CloudStorage) -> None:
    path = await bucket.save("material-1.pdf", b"%PDF \r\n\x00\xff")

    assert path.startswith("material-1-")
    assert path.endswith(".pdf")
    assert await bucket.load(path) == b"%PDF \r\n\x00\xff"


async def test_two_materials_with_one_name_stay_apart_and_nothing_is_overwritten(
    bucket: CloudStorage, google: FakeGoogle
) -> None:
    paths = [await bucket.save("material-1.txt", data) for data in (b"one", b"two")]

    assert [await bucket.load(path) for path in paths] == [b"one", b"two"]
    # Google refuses a file whose name is in use.
    assert google.preconditions == ["0", "0"]


async def test_a_deleted_material_is_gone_and_a_second_deletion_passes(
    bucket: CloudStorage, google: FakeGoogle
) -> None:
    path = await bucket.save("material-1.txt", b"one")

    await bucket.delete(path)
    await bucket.delete(path)

    assert google.files == {}


async def test_a_save_whose_reply_was_lost_gives_the_file_that_google_has(
    bucket: CloudStorage, google: FakeGoogle, monkeypatch: pytest.MonkeyPatch
) -> None:
    google.loses = 1
    # The library waits about a second before it tries again.
    monkeypatch.setattr("time.sleep", lambda _: None)

    path = await bucket.save("material-1.txt", b"one")

    assert google.files == {path: b"one"}
