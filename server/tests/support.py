import asyncio
import base64
import copy
import inspect
import io
import itertools
import json
import os
from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
from alembic import command
from alembic.config import Config
from pypdf import PdfReader
from sqlalchemy import TextClause, make_url, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from suro.app import create_app
from suro.database import Database, refuse_inside_a_transaction
from suro.doubt import doubt_check
from suro.models import Base, Learner, LedgerLine, Page
from suro.outside import AiReply, AiRequest, Attempt, OutsideServices
from suro.settings import database_url
from suro.tutor.tutor import TutorForm
from tests.pdf_support import make_pdf

SERVER_FOLDER = Path(__file__).parent.parent

# No test makes a paid call, so no test gets a key, or another way to sign in at Anthropic.
for name in [n for n in os.environ if n.endswith("_API_KEY") or n.startswith("ANTHROPIC_")]:
    del os.environ[name]


def refuse(*_: object, statement: str = "INSERT") -> None:
    """Stands in for a write that the database refuses."""
    raise DBAPIError(statement, {}, ValueError("The database refuses the value."))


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
    objective_id: str, concepts: list[Any], *, builds_on: tuple[str, ...] = ()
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


def doubt_list(doubts: tuple[tuple[int, str], ...]) -> list[dict[str, Any]]:
    """The doubted statements of a reply, for these pages and statements."""
    return [{"page": page, "statement": text} for page, text in doubts]


def doubts_json(*doubts: tuple[int, str]) -> str:
    """The reply of a check for doubted statements that names these pages and statements."""
    return json.dumps({"doubted_statements": doubt_list(doubts)})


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
        refused_by=("claude-sonnet-5-5",) if stop_reason == "refusal" else (),
    )


# Only models later than Claude 5.5 stop with it. The SDK does not list it yet.
OFF_SCHEMA = "schema_enforcement_failed"


def off_schema(text: str | None = None) -> AiReply:
    """A reply that Anthropic says never matched the schema. Its text is a usable one, so that only
    the stop reason can throw it away.
    """
    return ai_reply(text, stop_reason=OFF_SCHEMA)


def check_reply(*found: tuple[int, str]) -> AiReply:
    return ai_reply(doubts_json(*found))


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


def reading_page(number: int, line: str = "A page of the material.", **items: list[str]) -> dict:
    """The reading of one page. The items are names, terms, dates, and numbers."""
    lists = {kind: items.get(kind, []) for kind in ("names", "terms", "dates", "numbers")}
    return {"page": number, "line": line, **lists}


def reading_json(*pages: dict[str, Any]) -> str:
    return json.dumps({"pages": list(pages)})


@dataclass(frozen=True)
class Streamed:
    """A streamed reply: its text in these pieces, then the reply, or an exception."""

    pieces: list[str]
    then: AiReply | BaseException
    # Seconds between two pieces.
    pause: float = 0


# A function writes the reply to its request.
type Scripted = AiReply | BaseException | Streamed | Callable[[AiRequest], Scripted]


def in_pieces(text: str, count: int = 3) -> list[str]:
    size = max(1, -(-len(text) // count))
    return [text[start : start + size] for start in range(0, len(text), size)]


class ScriptedAi:
    """Answers each job with its scripted replies in order, then repeats the last one.

    It calls nothing. A reply that is an exception is raised. `replies` holds the replies of
    the split, and `scripts` the replies of the other jobs. A check for doubted statements with no
    script doubts nothing, and any other job with no script gets a reading that agrees with the
    text of every page. A streamed reply gives its text in pieces.
    """

    def __init__(self, *replies: Scripted) -> None:
        self.replies = list(replies) or [ai_reply()]
        self.scripts: dict[str, list[Scripted]] = {}
        self.requests: list[AiRequest] = []
        self.uploads: list[tuple[str, bytes, str]] = []
        # The files that are gone, and the ones whose deletion fails.
        self.deleted: list[str] = []
        self.keeps: set[str] = set()

    def jobs(self) -> list[str]:
        return [request.job for request in self.requests]

    async def next_reply(self, request: AiRequest) -> Scripted:
        refuse_inside_a_transaction()
        # A copy, so that a later change to a list of the caller cannot change what was sent.
        self.requests.append(copy.deepcopy(request))
        script = self.replies if request.job == "split" else self.scripts.get(request.job, [])
        if not script and request.job == "doubt_check":
            return check_reply()
        if not script:
            pages = range(1, self.page_count(request) + 1)
            return ai_reply(reading_json(*(reading_page(n) for n in pages)))
        return script.pop(0) if len(script) > 1 else script[0]

    async def send(
        self, request: AiRequest, on_text: Callable[[str], None] | None = None
    ) -> AiReply:
        reply = await self.next_reply(request)
        while callable(reply):
            reply = reply(request)
        if not isinstance(reply, Streamed):
            then: AiReply | BaseException = reply  # ty: ignore[invalid-assignment]
            reply = Streamed(in_pieces(then.text()) if isinstance(then, AiReply) else [], then)
        if on_text is not None:
            for piece in reply.pieces:
                on_text(piece)
                await asyncio.sleep(reply.pause)
        if isinstance(reply.then, BaseException):
            raise reply.then
        return reply.then

    def document(self, request: AiRequest) -> tuple[bytes, str]:
        """The bytes and the media type of the document that a request reads."""
        source = request.messages[0]["content"][0]["source"]
        if source["type"] == "file":
            _, data, media_type = self.uploads[int(source["file_id"].rsplit("_", 1)[1]) - 1]
            return data, media_type
        if source["type"] == "base64":
            return base64.b64decode(source["data"]), source["media_type"]
        return source["data"].encode(), source["media_type"]

    def page_count(self, request: AiRequest) -> int:
        data, media_type = self.document(request)
        if media_type == "application/pdf":
            return len(PdfReader(io.BytesIO(data)).pages)
        return data.count(b"[Page ")

    async def upload(self, name: str, data: bytes, media_type: str) -> str:
        refuse_inside_a_transaction()
        self.uploads.append((name, data, media_type))
        return f"file_scripted_{len(self.uploads)}"

    async def delete_file(self, file_id: str) -> None:
        refuse_inside_a_transaction()
        if file_id in self.keeps:
            raise ConnectionError("Anthropic does not answer.")
        self.deleted.append(file_id)


class HeldAi(ScriptedAi):
    """Replies only when the test lets it. `asked` is set at the first held request.

    A job holds only the replies of that job.
    """

    def __init__(self, job: str | None = None) -> None:
        super().__init__()
        self.job = job
        self.asked = asyncio.Event()
        self.release = asyncio.Event()

    async def next_reply(self, request: AiRequest) -> Scripted:
        reply = await super().next_reply(request)
        if self.job in (None, request.job):
            self.asked.set()
            await self.release.wait()
        return reply


_new_pdfs = itertools.count(1)


async def give_pdf(client: httpx.AsyncClient, pages: int | list[str | bytes] | bytes = 3) -> int:
    """Gives a new PDF of these pages, or this PDF. The same PDF twice is one material."""
    pdf = pages if isinstance(pages, bytes) else make_pdf(pages) + b"%% %d\n" % next(_new_pdfs)
    response = await client.post(
        "/api/materials/pdf", files={"file": ("a.pdf", pdf, "application/pdf")}
    )
    assert response.status_code == 202
    return response.json()["id"]


async def give_text(client: httpx.AsyncClient, text: str = "Cells.") -> int:
    return (await client.post("/api/materials/text", json={"text": text})).json()["id"]


def deletion_of_all_rows() -> TextClause:
    """The statement that empties each table. Only one, because each one waits for the database."""
    deletes = "; ".join(f"DELETE FROM {t.name}" for t in reversed(Base.metadata.sorted_tables))
    return text(f"DO $$ BEGIN {deletes}; END $$")


async def empty(database: Database) -> None:
    """Leaves only what each migrated database has: the owner's learner."""
    async with database.transaction() as db:
        await db.execute(deletion_of_all_rows())
        # The migration adds the owner's learner, so each test starts with it too.
        db.add(Learner(spends_owner_budget=True))


async def saved_pages(database: Database) -> list[Page]:
    async with database.transaction() as db:
        return list((await db.scalars(select(Page).order_by(Page.number))).all())


async def ledger_lines(database: Database, job: str | None = None) -> list[LedgerLine]:
    query = select(LedgerLine).order_by(LedgerLine.id)
    if job is not None:
        query = query.where(LedgerLine.job == job)
    async with database.transaction() as db:
        return list((await db.scalars(query)).all())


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


async def until_a_request_waits_for(db: AsyncSession) -> None:
    """Waits until another transaction waits for a lock of this one."""
    async with asyncio.timeout(5):
        while True:
            if await db.scalar(
                text(
                    "SELECT count(*) FROM pg_locks WHERE NOT granted "
                    "AND pg_backend_pid() = ANY(pg_blocking_pids(pid))"
                )
            ):
                return
            await asyncio.sleep(0.01)


def check_tasks() -> list[asyncio.Task]:
    """The checks for doubted statements that run in the background of the server."""
    return [task for task in asyncio.all_tasks() if task.get_name() == doubt_check.JOB]


async def checks_ended() -> None:
    """Waits for the checks that run beside the tutor's first call."""
    async with asyncio.timeout(5):
        await asyncio.gather(*check_tasks(), return_exceptions=True)


# Seconds that the close of a client gives to the background tasks of the app.
CLOSE_TIME_LIMIT = 5


def app_tasks() -> list[asyncio.Task]:
    """The tasks that run code of the server, whichever part of the app started them."""
    return [
        task
        for task in asyncio.all_tasks()
        if inspect.iscoroutine(coro := task.get_coro())
        and Path(coro.cr_code.co_filename).is_relative_to(SERVER_FOLDER / "suro")
    ]


async def app_tasks_ended() -> None:
    """Waits for the tasks of the app. After the time limit, it cancels them and fails."""
    async with asyncio.timeout(CLOSE_TIME_LIMIT):
        # A tutor reply that ends can leave a check that it started.
        while tasks := app_tasks():
            await asyncio.gather(*tasks, return_exceptions=True)


@asynccontextmanager
async def open_client(
    database: Database, outside: OutsideServices, tutor_form: TutorForm | None = None
) -> AsyncGenerator[httpx.AsyncClient]:
    """Sends requests to Suro's API, with no server process and no network.

    A request returns after its background step has ended. On close, it waits for every task
    that the app still runs, so that none of them saves into the next test.
    """
    app = create_app(
        database,
        outside,
        web_origin="http://web.test",
        allowed_hosts=["suro.test"],
        tutor_form=tutor_form,
    )
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://suro.test") as client:
        try:
            yield client
        finally:
            await app_tasks_ended()


def alembic_config(url: str) -> Config:
    config = Config(SERVER_FOLDER / "alembic.ini")
    config.attributes["database_url"] = url
    return config


def slot_suffix() -> str:
    """What a run of pytest adds to the names that another run must not share: see ADR 0018.

    It is "_slot1" when SURO_TEST_SLOT is 1, and empty when a run has no slot.
    """
    slot = os.environ.get("SURO_TEST_SLOT", "")
    if slot and slot not in tuple("123456789"):
        raise ValueError(f"SURO_TEST_SLOT is {slot!r}, and it must be a digit from 1 to 9")
    return f"_slot{slot}" if slot else ""


def name_for_this_run(name: str) -> str:
    """Returns the name of a test database with the slot and the worker of this run.

    Each worker of `pytest -n` gets its own copy: "suro_behavior_test" becomes
    "suro_behavior_gw0_test", or "suro_behavior_slot1_gw0_test" in a run with a slot.
    """
    if not name.endswith("_test"):
        raise ValueError(f"{name} is deleted and made again, so its name must end with _test")
    worker = os.environ.get("PYTEST_XDIST_WORKER")
    worker_suffix = f"_{worker}" if worker else ""
    return f"{name.removesuffix('_test')}{slot_suffix()}{worker_suffix}_test"


async def prepare_test_database(name: str) -> str:
    """Makes an empty database, runs every migration on it, and returns its URL.

    The database gets the name that `name_for_this_run` returns.
    """
    name = name_for_this_run(name)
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
