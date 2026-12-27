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
from pypdf import PdfReader, PdfWriter
from sqlalchemy import make_url, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from suro.app import create_app
from suro.database import Database, refuse_inside_a_transaction
from suro.doubt import doubt_check
from suro.models import Learner, LedgerLine, Page
from suro.outside import AiReply, AiRequest, Attempt, OutsideServices
from suro.settings import database_url
from suro.tutor.tutor import TutorForm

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


type Scripted = AiReply | BaseException | Streamed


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
        if not isinstance(reply, Streamed):
            reply = Streamed(in_pieces(reply.text()) if isinstance(reply, AiReply) else [], reply)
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


def pdf_from(objects: list[bytes]) -> bytes:
    """A PDF of these objects, numbered from 1. The first one is the catalog."""
    pdf = b"%PDF-1.7\n"
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    xref = len(pdf)
    pdf += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    pdf += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    return pdf + b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1,
        xref,
    )


def pdf_stream(data: bytes, entries: bytes = b"") -> bytes:
    return b"<< %s /Length %d >>\nstream\n%s\nendstream" % (entries, len(data), data)


# The contents of pages that Suro cannot read, or that are empty.
PICTURE = b"q 100 0 0 100 0 0 cm /Im1 Do Q"
DRAWING = b"/Fm1 Do"  # A line, inside a form.
BROKEN = b"BT /F2 12 Tf 20 100 Td (ABCDEFGHIJKLMNOPQRSTUVWXYZ) Tj ET"  # Private-use characters.
EMPTY = b""
# The text "Cells make energy." with a NUL and a lone surrogate after "Cells".
NUL_AND_SURROGATE = (
    b"BT /F1 12 Tf 20 100 Td (Cells) Tj /F3 12 Tf (AB) Tj /F1 12 Tf ( make energy.) Tj ET"
)

# Every page has the same resources, as in many real PDFs, and uses only some of them.
_SHARED = [
    b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    # A map from A to Z to the private-use characters from U+E000.
    pdf_stream(
        b"/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapName /Broken def "
        b"1 begincodespacerange <00> <FF> endcodespacerange 1 beginbfrange <41> <5A> <E000> "
        b"endbfrange endcmap CMapName currentdict /CMap defineresource pop end end"
    ),
    b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /ToUnicode 4 0 R >>",
    pdf_stream(
        b"PICTURE",
        b"/Type /XObject /Subtype /Image /Width 7 /Height 1 /ColorSpace /DeviceGray "
        b"/BitsPerComponent 8",
    ),
    pdf_stream(b"0 0 m 100 100 l S", b"/Type /XObject /Subtype /Form /BBox [0 0 200 200]"),
    # A map from A to NUL, and from B to a lone surrogate.
    pdf_stream(
        b"1 begincodespacerange <00> <FF> endcodespacerange "
        b"2 beginbfchar <41> <0000> <42> <D800> endbfchar"
    ),
    b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /ToUnicode 8 0 R >>",
    b"<< /Font << /F1 3 0 R /F2 5 0 R /F3 9 0 R >> /XObject << /Im1 6 0 R /Fm1 7 0 R >> >>",
]


def text_page(text: str) -> bytes:
    """The contents of a page that writes this ASCII text."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    return b"BT /F1 12 Tf 20 100 Td (%s) Tj ET" % escaped.encode("ascii")


def make_pdf(
    pages: int | list[str | bytes] = 3, *, algorithm: str | None = None, user_password: str = ""
) -> bytes:
    """A PDF of pages of 200 x 200 points. A page is a text, or the contents of a page."""
    if isinstance(pages, int):
        pages = [f"Page {n} says that cells make energy from food." for n in range(1, pages + 1)]
    first_page = 3 + len(_SHARED)
    kids = b" ".join(b"%d 0 R" % (first_page + 2 * n) for n in range(len(pages)))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [%s] /Count %d >>" % (kids, len(pages)),
        *_SHARED,
    ]
    for page in pages:
        contents = text_page(page) if isinstance(page, str) else page
        objects.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Resources 10 0 R "
            b"/Contents %d 0 R >>" % (len(objects) + 2)
        )
        objects.append(pdf_stream(contents))
    pdf = pdf_from(objects)
    if not algorithm:
        return pdf
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(pdf)))
    writer.encrypt(user_password=user_password, owner_password="owner", algorithm=algorithm)
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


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
