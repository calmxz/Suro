from collections.abc import AsyncIterator

import httpx
import pytest

from suro.guard import DEFAULT_BODY_LIMIT, body_limit
from suro.material.intake import SIZE_LIMIT
from suro.settings import allowed_hosts
from tests.support import ScriptedAi

TEXT = "/api/materials/text"
PDF = "/api/materials/pdf"


@pytest.mark.parametrize("origin", ["http://evil.example", "null"])
async def test_a_post_from_another_origin_is_refused(
    client: httpx.AsyncClient, ai: ScriptedAi, origin: str
) -> None:
    response = await client.post(TEXT, json={"text": "Cells."}, headers={"Origin": origin})

    assert response.status_code == 403
    assert ai.requests == []


async def test_a_post_from_the_learner_app_or_with_no_origin_passes(
    client: httpx.AsyncClient,
) -> None:
    from_app = await client.post(
        TEXT, json={"text": "Cells."}, headers={"Origin": "http://web.test"}
    )
    from_curl = await client.post(TEXT, json={"text": "Cells."})

    assert (from_app.status_code, from_curl.status_code) == (202, 202)
    # The learner app can read the reply.
    assert from_app.headers["access-control-allow-origin"] == "http://web.test"


async def test_a_deletion_from_another_origin_is_refused(client: httpx.AsyncClient) -> None:
    material_id = (await client.post(TEXT, json={"text": "Cells."})).json()["id"]

    response = await client.delete(
        f"/api/materials/{material_id}", headers={"Origin": "http://evil.example"}
    )

    assert response.status_code == 403
    assert (await client.get(f"/api/materials/{material_id}")).status_code == 200


async def test_a_get_from_another_origin_passes(client: httpx.AsyncClient) -> None:
    started = await client.post(TEXT, json={"text": "Cells."})

    response = await client.get(
        f"/api/materials/{started.json()['id']}", headers={"Origin": "http://evil.example"}
    )

    assert response.status_code == 200


async def test_a_request_for_another_host_is_refused(client: httpx.AsyncClient) -> None:
    response = await client.post(TEXT, json={"text": "Cells."}, headers={"Host": "evil.example"})

    assert response.status_code == 400


async def test_a_body_too_large_by_its_length_is_refused_before_it_is_read(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    response = await client.post(
        PDF,
        content=b"x",
        headers={"Content-Length": str(10 * SIZE_LIMIT), "Origin": "http://web.test"},
    )

    assert response.status_code == 413
    assert (
        response.json()["detail"]
        == "This file is larger than 25 MB. Choose a file of 25 MB or less."
    )
    assert response.headers["access-control-allow-origin"] == "http://web.test"
    assert ai.uploads == []


@pytest.mark.parametrize(
    ("path", "message"),
    [
        (PDF, "This file is larger than 25 MB. Choose a file of 25 MB or less."),
        (TEXT, "This text is larger than 25 MB. Paste a shorter text."),
    ],
)
async def test_a_body_with_no_length_is_counted_and_refused_when_too_large(
    client: httpx.AsyncClient, ai: ScriptedAi, path: str, message: str
) -> None:
    async def chunks() -> AsyncIterator[bytes]:
        if path == PDF:
            yield b'--x\r\nContent-Disposition: form-data; name="file"; filename="a.pdf"\r\n\r\n'
        for _ in range(200):
            yield b"x" * 1024 * 1024

    kind = "multipart/form-data; boundary=x" if path == PDF else "application/json"
    response = await client.post(path, content=chunks(), headers={"Content-Type": kind})

    assert response.status_code == 413
    assert response.json()["detail"] == message
    assert ai.uploads == []


async def test_a_valid_text_with_json_escapes_passes(client: httpx.AsyncClient) -> None:
    # Each quote is one byte of text, and two bytes in JSON.
    response = await client.post(TEXT, json={"text": '"' * SIZE_LIMIT})

    assert response.status_code == 202


def test_the_allowed_hosts_are_read_without_spaces_and_empty_parts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SURO_ALLOWED_HOSTS", "localhost, suro.example.com,,")

    assert allowed_hosts() == ["localhost", "suro.example.com"]


async def test_only_a_pdf_gets_the_largest_body_limit(client: httpx.AsyncClient) -> None:
    paths = (await client.get("/openapi.json")).json()["paths"]
    with_body = [
        path for path, methods in paths.items() if "requestBody" in methods.get("post", {})
    ]

    assert [path for path in with_body if body_limit(path) == DEFAULT_BODY_LIMIT] == [PDF]
