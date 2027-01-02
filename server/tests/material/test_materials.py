import asyncio
import secrets
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select

from suro.database import Database
from suro.models import BuildsOn, Concept, Material, Objective, QuizQuestion
from suro.outside import OutsideServices
from suro.outside.storage import LocalStorage
from tests.pdf_support import make_pdf
from tests.support import (
    FixedClock,
    ScriptedAi,
    ai_reply,
    concept,
    give_pdf,
    give_text,
    objective,
    open_client,
    split_json,
)


async def saved_material(database: Database, material_id: int) -> Material:
    async with database.transaction() as db:
        return await db.get_one(Material, material_id)


async def test_the_split_writes_a_criterion_that_holds_only_what_the_question_asks_for(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    await client.post("/api/materials/text", json={"text": "Cells make energy."})

    text = ai.requests[-1].messages[0]["content"][1]["text"]
    assert (
        "holds each part that the question asks for, and nothing that it does not ask for" in text
    )


async def test_a_pasted_text_is_saved_uploaded_once_and_split(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    response = await client.post("/api/materials/text", json={"text": "Cells make energy."})

    assert response.status_code == 202
    material_id = response.json()["id"]
    material = await saved_material(empty_database, material_id)
    assert (material.kind, material.page_count, material.status) == ("text", 1, "ready")
    assert material.copy_path is not None
    assert material.file_id == "file_scripted_1"
    assert [(name, media_type) for name, _, media_type in ai.uploads] == [
        (f"material-{material_id}.txt", "text/plain")
    ]
    assert ai.jobs() == ["reading_check", "split"]
    split = ai.requests[1]
    assert split.messages[0]["content"][0]["source"] == {
        "type": "file",
        "file_id": "file_scripted_1",
    }
    assert "[Page N] marks the start of page N" in split.messages[0]["content"][1]["text"]


async def test_a_pdf_is_saved_uploaded_once_and_split(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    pdf = make_pdf(pages=3)

    response = await client.post(
        "/api/materials/pdf", files={"file": ("notes.pdf", pdf, "application/pdf")}
    )

    assert response.status_code == 202
    material_id = response.json()["id"]
    material = await saved_material(empty_database, material_id)
    assert (material.kind, material.page_count, material.status) == ("pdf", 3, "ready")
    assert ai.uploads == [(f"material-{material_id}.pdf", pdf, "application/pdf")]
    assert ai.jobs() == ["reading_check", "split"]
    request = ai.requests[1]
    assert (request.job, request.model, request.effort) == ("split", "claude-sonnet-5-6", "medium")
    assert request.max_tokens == 64_000
    assert request.output_schema is not None
    # The reply keeps the order of the properties.
    fields = ["session_name", "stated_objectives_found", "objectives", "conflicts"]
    assert list(request.output_schema["properties"]) == fields
    assert request.output_schema["required"] == fields
    assert "[Page N]" not in request.messages[0]["content"][1]["text"]


async def test_suros_own_copy_is_the_material_as_given(
    client: httpx.AsyncClient, empty_database: Database, storage: LocalStorage
) -> None:
    text = "  Cells\r\nmake\t\tenergy.\n\n"
    pdf = make_pdf(pages=1)

    text_id = (await client.post("/api/materials/text", json={"text": text})).json()["id"]
    pdf_id = (
        await client.post("/api/materials/pdf", files={"file": ("a.pdf", pdf, "application/pdf")})
    ).json()["id"]

    text_copy = (await saved_material(empty_database, text_id)).copy_path
    pdf_copy = (await saved_material(empty_database, pdf_id)).copy_path
    assert text_copy is not None and pdf_copy is not None
    assert Path(text_copy).parent == storage.folder
    assert await asyncio.to_thread(Path(text_copy).read_bytes) == text.encode()
    assert await asyncio.to_thread(Path(pdf_copy).read_bytes) == pdf


async def test_a_long_text_goes_to_the_ai_with_a_page_marker_before_each_500_words(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    words = [f"w{n}" for n in range(1, 1202)]
    text = " ".join(words[:700]) + "\n" + " ".join(words[700:])

    material_id = (await client.post("/api/materials/text", json={"text": text})).json()["id"]

    assert (await saved_material(empty_database, material_id)).page_count == 3
    sent = ai.uploads[0][1].decode()
    assert sent.startswith("[Page 1]\nw1 w2 ")
    assert "w500 \n[Page 2]\nw501 w502" in sent
    assert "w1000 \n[Page 3]\nw1001 " in sent
    assert sent.endswith("w1201")
    assert sent.count("[Page") == 3


async def test_a_full_split_is_saved_and_returned_in_suros_order(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.replies = [
        ai_reply(
            split_json(
                [
                    objective("O1", [concept("C1", "fact_or_definition"), concept("C2")]),
                    objective(
                        "O2", [concept("C3", pages=[2, 3]), concept("C4")], builds_on=("C1",)
                    ),
                ],
                session_name="How cells make energy",
                conflicts=["Page 1 and page 3 give two dates."],
            )
        )
    ]

    material_id = await give_pdf(client)
    response = await client.get(f"/api/materials/{material_id}")

    async with empty_database.transaction() as db:
        material = await db.get_one(Material, material_id)
        objectives = (await db.scalars(select(Objective).order_by(Objective.position))).all()
        concepts = (await db.scalars(select(Concept).order_by(Concept.id))).all()
        questions = (await db.scalars(select(QuizQuestion).order_by(QuizQuestion.id))).all()
        builds_on = (await db.scalars(select(BuildsOn))).all()
    assert response.json() == {
        "id": material_id,
        "state": "ready",
        "activity": None,
        "is_long": False,
        "session_name": "How cells make energy",
        "objectives": [
            {
                "id": objectives[0].id,
                "title": "Objective O1",
                "removed": False,
                "concepts": [{"name": "Concept C1"}, {"name": "Concept C2"}],
                "builds_on_later": [],
                "builds_on_removed": [],
                "can_quiz": True,
            },
            {
                "id": objectives[1].id,
                "title": "Objective O2",
                "removed": False,
                "concepts": [{"name": "Concept C3"}, {"name": "Concept C4"}],
                "builds_on_later": [],
                "builds_on_removed": [],
                "can_quiz": True,
            },
        ],
        "unreadable_pages": [],
        "has_readable_pages": True,
        "unchecked_pages": [],
        "readings": [],
        "readings_closed": False,
        "question_types": [],
        "change": None,
    }
    assert material.conflicts == ["Page 1 and page 3 give two dates."]
    assert material.broken_rules == []
    assert [(o.position, o.title, o.from_material) for o in objectives] == [
        (0, "Objective O1", False),
        (1, "Objective O2", False),
    ]
    c1, c2, c3, _ = concepts
    assert (c1.objective_id, c1.position, c1.kind) == (objectives[0].id, 0, "fact_or_definition")
    assert (c3.objective_id, c3.position, c3.pages) == (objectives[1].id, 0, [2, 3])
    assert c3.quote == "The material states C3 in these words."
    assert [(q.concept_id, q.position, q.type) for q in questions[:3]] == [
        (c1.id, 0, "explain"),
        (c2.id, 0, "explain"),
        (c2.id, 1, "apply"),
    ]
    assert questions[0].short_answer == "Answer 1 on C1."
    assert questions[0].mastery_criterion == "Criterion 1 on C1."
    assert [(b.objective_id, b.concept_id) for b in builds_on] == [(objectives[1].id, c1.id)]


async def test_no_reply_holds_a_file_id(client: httpx.AsyncClient, ai: ScriptedAi) -> None:
    started = await client.post("/api/materials/text", json={"text": "Cells make energy."})
    shown = await client.get(f"/api/materials/{started.json()['id']}")

    assert ai.uploads
    assert "file_" not in started.text
    assert "file_" not in shown.text


class FailingUploadAi(ScriptedAi):
    async def upload(self, name: str, data: bytes, media_type: str) -> str:
        raise ConnectionError("The network is down.")


async def test_the_own_copy_is_named_in_the_database_when_the_upload_fails(
    empty_database: Database, storage: LocalStorage
) -> None:
    services = OutsideServices(ai=FailingUploadAi(), clock=FixedClock(), storage=storage)
    async with open_client(empty_database, services) as client:
        material_id = await give_text(client)

    material = await saved_material(empty_database, material_id)
    assert material.status == "failed"
    assert material.copy_path is not None
    assert await asyncio.to_thread(Path(material.copy_path).read_bytes) == b"Cells."


async def test_two_copies_with_one_name_are_both_kept(storage: LocalStorage) -> None:
    first = await storage.save("material-1.txt", b"first")
    second = await storage.save("material-1.txt", b"second")

    assert first != second
    assert await asyncio.to_thread(Path(first).read_bytes) == b"first"
    assert await asyncio.to_thread(Path(second).read_bytes) == b"second"


async def test_a_deleted_copy_is_gone_and_a_second_deletion_passes(storage: LocalStorage) -> None:
    path = await storage.save("material-1.txt", b"first")

    await storage.delete(path)
    await storage.delete(path)

    assert not await asyncio.to_thread(Path(path).exists)


async def test_a_copy_never_overwrites_a_file(
    storage: LocalStorage, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(secrets, "token_hex", lambda _: "same")
    first = await storage.save("material-1.txt", b"first")

    with pytest.raises(FileExistsError):
        await storage.save("material-1.txt", b"second")
    assert await asyncio.to_thread(Path(first).read_bytes) == b"first"
