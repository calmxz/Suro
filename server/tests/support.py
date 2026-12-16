import asyncio
import io
import json
import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
from alembic import command
from alembic.config import Config
from pypdf import PdfWriter
from sqlalchemy import make_url, select, text
from sqlalchemy.ext.asyncio import create_async_engine

from suro.app import create_app
from suro.database import Database, refuse_inside_a_transaction
from suro.models import Learner, LedgerLine
from suro.outside import AiReply, AiRequest, Attempt, OutsideServices
from suro.settings import database_url

SERVER_FOLDER = Path(__file__).parent.parent

# No test makes a paid call, so no test gets a key.
for name in [name for name in os.environ if name.endswith("_API_KEY")]:
    del os.environ[name]


class FixedClock:
    def __init__(self) -> None:
        self.time = datetime(2026, 1, 1, tzinfo=UTC)

    def now(self) -> datetime:
        return self.time


def concept(
    concept_id: str, kind: str = "idea", *, pages: list[int] | None = None, quote: str = ""
) -> dict[str, Any]:
    types = ["explain"] if kind == "fact_or_definition" else ["explain", "apply"]
    return {
        "id": concept_id,
        "name": f"Concept {concept_id}",
        "kind": kind,
        "pages": [1] if pages is None else pages,
        "quote": quote or f"The material states {concept_id} in these words.",
        "questions": [
            {
                "type": question_type,
                "question": f"Question {n} on {concept_id}?",
                "short_answer": f"Answer {n} on {concept_id}.",
                "mastery_criterion": f"Criterion {n} on {concept_id}.",
            }
            for n, question_type in enumerate(types, 1)
        ],
    }


def objective(
    objective_id: str, concepts: list[dict[str, Any]], *, builds_on: tuple[str, ...] = ()
) -> dict[str, Any]:
    return {
        "id": objective_id,
        "title": f"Objective {objective_id}",
        "from_material": False,
        "builds_on": list(builds_on),
        "concepts": concepts,
    }


def split_json(objectives: list[dict[str, Any]] | None = None, **fields: Any) -> str:
    """A reply of the split that breaks no rule, unless the test changes it."""
    if objectives is None:
        objectives = [
            objective("O1", [concept("C1", "fact_or_definition"), concept("C2")]),
            objective("O2", [concept("C3"), concept("C4", "procedure_or_calculation")]),
        ]
    reply = {
        "session_name": "The test material",
        "material_states_objectives": False,
        "stated_objectives_found": [],
        "objectives": objectives,
        "conflicts": [],
        "notes": "",
    }
    return json.dumps(reply | fields)


def ai_reply(
    text: str | None = None,
    *,
    stop_reason: str = "end_turn",
    refusal_category: str | None = None,
    attempts: list[Attempt] | None = None,
) -> AiReply:
    return AiReply(
        content=[{"type": "text", "text": split_json() if text is None else text}],
        stop_reason=stop_reason,
        refusal_category=refusal_category,
        model="claude-sonnet-5-5",
        request_id="req_scripted",
        attempts=attempts or [Attempt("claude-sonnet-5-5", 1000, 1000, 0, 0)],
    )


def split_request() -> AiRequest:
    return AiRequest(
        job="split",
        model="claude-sonnet-5-5",
        effort="high",
        system="",
        messages=[],
        output_schema=None,
        max_tokens=1000,
    )


class ScriptedAi:
    """Gives the scripted replies in order, then repeats the last one. It calls nothing.

    A reply that is an exception is raised.
    """

    def __init__(self, *replies: AiReply | Exception) -> None:
        self.replies = list(replies) or [ai_reply()]
        self.requests: list[AiRequest] = []
        self.uploads: list[tuple[str, bytes, str]] = []

    async def send(self, request: AiRequest) -> AiReply:
        refuse_inside_a_transaction()
        self.requests.append(request)
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, Exception):
            raise reply
        return reply

    async def upload(self, name: str, data: bytes, media_type: str) -> str:
        refuse_inside_a_transaction()
        self.uploads.append((name, data, media_type))
        return f"file_scripted_{len(self.uploads)}"


def make_pdf(pages: int = 3, *, algorithm: str | None = None, user_password: str = "") -> bytes:
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=200, height=200)
    if algorithm:
        writer.encrypt(user_password=user_password, owner_password="owner", algorithm=algorithm)
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


async def give_pdf(client: httpx.AsyncClient, pages: int = 3) -> int:
    response = await client.post(
        "/api/materials/pdf", files={"file": ("a.pdf", make_pdf(pages), "application/pdf")}
    )
    assert response.status_code == 202
    return response.json()["id"]


async def give_text(client: httpx.AsyncClient, text: str = "Cells.") -> int:
    return (await client.post("/api/materials/text", json={"text": text})).json()["id"]


async def spend(database: Database, dollars: str, at: datetime) -> None:
    async with database.transaction() as db:
        learner = (await db.scalars(select(Learner))).one()
        db.add(
            LedgerLine(
                learner_id=learner.id,
                job="split",
                model_asked="claude-sonnet-5-5",
                effort="high",
                input_tokens=0,
                output_tokens=0,
                cache_write_tokens=0,
                cache_read_tokens=0,
                cost=Decimal(dollars),
                stop_reason="end_turn",
                created_at=at,
            )
        )


@asynccontextmanager
async def open_client(
    database: Database, outside: OutsideServices
) -> AsyncGenerator[httpx.AsyncClient]:
    """Sends requests to Suro's API, with no server process and no network.

    A request returns after its background step has ended.
    """
    app = create_app(database, outside, web_origin="http://web.test", allowed_hosts=["suro.test"])
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://suro.test") as client:
        yield client


def alembic_config(url: str) -> Config:
    config = Config(SERVER_FOLDER / "alembic.ini")
    config.attributes["database_url"] = url
    return config


async def prepare_test_database(name: str) -> str:
    """Makes an empty database, runs every migration on it, and returns its URL."""
    if not name.endswith("_test"):
        raise ValueError(f"{name} is deleted and made again, so its name must end with _test")
    main_url = make_url(database_url())
    engine = create_async_engine(main_url, isolation_level="AUTOCOMMIT")
    async with engine.connect() as connection:
        await connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        await connection.execute(text(f'CREATE DATABASE "{name}"'))
    await engine.dispose()

    url = main_url.set(database=name).render_as_string(hide_password=False)
    # Alembic starts its own event loop, so it needs its own thread.
    await asyncio.to_thread(command.upgrade, alembic_config(url), "head")
    return url
