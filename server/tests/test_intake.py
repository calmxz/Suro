import io
import json

import httpx
import pytest
from pypdf import PdfWriter
from sqlalchemy import func, select

from suro.database import Database
from suro.material.intake import SIZE_LIMIT
from suro.models import Material
from suro.outside.storage import LocalStorage
from tests.support import ScriptedAi, make_pdf


async def assert_nothing_happened(
    database: Database, ai: ScriptedAi, storage: LocalStorage
) -> None:
    async with database.transaction() as db:
        assert await db.scalar(select(func.count()).select_from(Material)) == 0
    assert not storage.folder.exists()
    assert ai.uploads == []
    assert ai.requests == []


def pdf_of_exactly(size: int) -> bytes:
    """A readable PDF with padding in its metadata, so that it has exactly this size."""
    padding = 0
    while True:
        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        writer.add_metadata({"/Padding": "x" * padding})
        output = io.BytesIO()
        writer.write(output)
        if len(output.getvalue()) == size:
            return output.getvalue()
        padding += size - len(output.getvalue())


@pytest.mark.parametrize(
    ("pdf", "status", "words"),
    [
        (b"%PDF-1.7\n" + b"\0" * SIZE_LIMIT, 413, "larger than 25 MB"),
        (b"Plain words, not a PDF.", 400, "not a PDF"),
        (b"x" * 1024 + make_pdf(1), 400, "not a PDF"),
        (b"%PDF-1.7\n1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\ntrailer", 400, "not a PDF"),
        (make_pdf(2, algorithm="RC4-128", user_password="secret"), 400, "password or encryption"),
        (make_pdf(2, algorithm="AES-256", user_password="secret"), 400, "password or encryption"),
        (make_pdf(2, algorithm="AES-128"), 400, "password or encryption"),
        (make_pdf(0), 400, "no pages"),
        (make_pdf(601), 413, "This material is too long for Suro. Give a shorter part of it."),
    ],
    ids=[
        "over 25 MB",
        "not a PDF",
        "header after 1,024 bytes",
        "broken PDF",
        "RC4",
        "AES-256",
        "empty password",
        "no pages",
        "over 600 pages",
    ],
)
async def test_a_refused_file_makes_no_storage_upload_or_ai_call(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    storage: LocalStorage,
    pdf: bytes,
    status: int,
    words: str,
) -> None:
    # The name and the declared type say PDF, whatever the content is.
    response = await client.post(
        "/api/materials/pdf", files={"file": ("notes.pdf", pdf, "application/pdf")}
    )

    assert response.status_code == status
    assert words in response.json()["detail"]
    await assert_nothing_happened(empty_database, ai, storage)


@pytest.mark.parametrize(
    ("text", "status", "words"),
    [
        ("a" * (SIZE_LIMIT + 1), 413, "larger than 25 MB"),
        ("é" * (SIZE_LIMIT // 2 + 1), 413, "larger than 25 MB"),
        (" \n\t ", 400, "empty"),
        ("a\ud800b", 400, "not valid text"),
    ],
    ids=["over 25 MB", "over 25 MB in bytes", "empty", "broken character"],
)
async def test_a_refused_text_makes_no_storage_upload_or_ai_call(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    storage: LocalStorage,
    text: str,
    status: int,
    words: str,
) -> None:
    # json.dumps escapes a broken character, as a hostile client can.
    body = json.dumps({"text": text})
    response = await client.post(
        "/api/materials/text", content=body, headers={"Content-Type": "application/json"}
    )

    assert response.status_code == status
    assert words in response.json()["detail"]
    await assert_nothing_happened(empty_database, ai, storage)


async def test_a_pdf_of_exactly_25_mb_is_accepted(client: httpx.AsyncClient) -> None:
    pdf = pdf_of_exactly(SIZE_LIMIT)

    response = await client.post(
        "/api/materials/pdf", files={"file": ("notes.pdf", pdf, "application/pdf")}
    )

    assert response.status_code == 202


async def test_a_text_of_exactly_25_mb_is_accepted(client: httpx.AsyncClient) -> None:
    response = await client.post("/api/materials/text", json={"text": "a" * SIZE_LIMIT})

    assert response.status_code == 202


async def test_a_pdf_of_exactly_600_pages_is_accepted(client: httpx.AsyncClient) -> None:
    pdf = make_pdf(600)

    response = await client.post(
        "/api/materials/pdf", files={"file": ("notes.pdf", pdf, "application/pdf")}
    )

    assert response.status_code == 202


async def test_a_pdf_with_bytes_before_its_header_is_accepted_and_sent_unchanged(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    pdf = b"\n\xef\xbb\xbfA line of junk\n" + make_pdf(2)

    response = await client.post(
        "/api/materials/pdf", files={"file": ("notes.pdf", pdf, "application/pdf")}
    )

    assert response.status_code == 202
    assert ai.uploads[0][1] == pdf
