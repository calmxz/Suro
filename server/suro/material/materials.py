"""The owner gives a material, and Suro reads it into objectives in a background step."""

import asyncio
import hashlib
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import partial
from typing import Annotated, Any, Literal, cast
from uuid import UUID

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from suro import replies
from suro.database import Database
from suro.ledger import OWNER_BUDGET, next_reset, owner_spending
from suro.material import intake, reading, split, text_layer
from suro.material.objective_saving import save_split
from suro.models import Learner, Material, Page
from suro.outside import CALL_TIME_LIMIT, Clock, OutsideServices
from suro.review.review_view import ChangeView, ObjectiveView, change_view, review_objectives
from suro.saving import save
from suro.sessions import session_name
from suro.sessions.deleting import clear_session, delete_files
from suro.tutor.tutor import PracticeType
from suro.tutor.tutor_queries import unreadable_pages

log = logging.getLogger(__name__)

# A step that a server stop cut off ends by itself after this time.
STEP_EXPIRY = timedelta(hours=2)
# A step makes up to three AI calls: the reading check, the second reading, and the split.
assert STEP_EXPIRY > 3 * CALL_TIME_LIMIT


class Problem(BaseModel):
    detail: str


class PastedText(BaseModel):
    text: str


class MaterialStarted(BaseModel):
    id: int


class MaterialGiven(MaterialStarted):
    # The learner gave this material before, so its session goes on.
    given_before: bool


# "refused": the model refused the split, and the learner can try only the split again.
State = Literal[
    "reading", "failed", "refused", "too_long", "unreadable", "unreadable_pages", "ready"
]


class UnreadablePage(BaseModel):
    number: int
    reason: text_layer.Reason


class MaterialView(BaseModel):
    id: int
    state: State
    session_name: str
    objectives: list[ObjectiveView]
    # The pages that Suro could not read. It does not teach or check them.
    unreadable_pages: list[UnreadablePage]
    # The types of practice question that the learner prefers. Empty: Suro chooses.
    question_types: list[PracticeType]
    # The learner's last request to change the objectives. None before the first one.
    change: ChangeView | None


NO_MATERIAL = "Suro has no material with this number."

# The suffix and the media type of a file of each kind of material.
FILE_TYPES = {"pdf": ("pdf", "application/pdf"), "text": ("txt", "text/plain")}

REFUSALS: dict[int | str, dict[str, Any]] = {
    status: {"model": Problem} for status in (400, 409, 413, 429)
}


@dataclass(frozen=True)
class Claim:
    """A learner's step that a request claimed: a tutor reply, a known quiz, or a change."""

    learner_id: int
    material_id: int
    started_at: datetime
    # The ID that the screen gave the request.
    message_id: UUID | None = None


async def lock_learner(db: AsyncSession) -> Learner:
    # The lock makes a second request wait here until the first one has its step.
    learner = await db.scalar(select(Learner).where(Learner.spends_owner_budget).with_for_update())
    if learner is None:
        raise RuntimeError("The database has no owner's learner.")
    return learner


BUSY_READING = (
    "Suro is still working on your other material. Wait until it is done, then try again."
)


def step_held(learner: Learner, now: datetime) -> bool:
    """The learner has a step that started and has not expired yet."""
    return learner.step_started_at is not None and now - learner.step_started_at < STEP_EXPIRY


async def check_budget(db: AsyncSession, now: datetime, *, used_up: str) -> None:
    """Refuses a paid call when the owner's budget of the month is used up."""
    if await owner_spending(db, now) >= OWNER_BUDGET:
        raise HTTPException(
            429, f"Suro has used its budget for this month. {used_up} {next_reset(now):%d %B %Y}."
        )


async def claim_step(
    db: AsyncSession,
    learner: Learner,
    now: datetime,
    *,
    used_up: str = "It can read a new material again on",
    busy: str = BUSY_READING,
) -> None:
    """Checks the limits and records the start of a step, in the caller's transaction."""
    await check_budget(db, now, used_up=used_up)
    if step_held(learner, now):
        raise HTTPException(409, busy)
    learner.step_started_at = now


async def end_step(db: AsyncSession, learner_id: int, started_at: datetime) -> None:
    """Ends the learner's step, if it is still the one that started at this time."""
    await db.execute(
        update(Learner)
        .where(Learner.id == learner_id, Learner.step_started_at == started_at)
        .values(step_started_at=None)
    )


def step_expired(material: Material, now: datetime) -> bool:
    return now - material.step_started_at >= STEP_EXPIRY


def state_of(material: Material, now: datetime) -> State:
    """The state for the learner. A reading that a server stop cut off has failed.

    A second try of only the split goes back to "refused", because the reading is paid and saved.
    """
    if material.status == "splitting":
        return "refused" if step_expired(material, now) else "reading"
    if material.status == "reading" and step_expired(material, now):
        return "failed"
    return cast("State", material.status)


def fingerprint_of(kind: str, data: bytes) -> str:
    """The mark by which Suro recognizes a material. The kind counts: a text can have the bytes
    of a PDF."""
    return f"{kind}:{hashlib.sha256(data).hexdigest()}"


async def material_view_in(db: AsyncSession, now: datetime, material_id: int) -> MaterialView:
    """The material with its objectives, as the screens before the teaching show it."""
    material = await db.scalar(
        select(Material)
        .join(Learner, Learner.id == Material.learner_id)
        .where(Material.id == material_id, Learner.spends_owner_budget)
    )
    if material is None:
        raise HTTPException(404, NO_MATERIAL)
    objectives = await review_objectives(db, material_id)
    unreadable = (
        await db.execute(
            select(Page.number, Page.unreadable_reason)
            .where(Page.material_id == material_id, Page.unreadable_reason.is_not(None))
            .order_by(Page.number)
        )
    ).all()
    return MaterialView(
        id=material.id,
        state=state_of(material, now),
        session_name=material.session_name,
        objectives=objectives,
        unreadable_pages=[
            UnreadablePage(number=number, reason=reason)
            for number, reason in unreadable
            if reason is not None
        ],
        question_types=cast("list[PracticeType]", material.question_types),
        change=change_view(material, expired=step_expired(material, now)),
    )


async def material_view(database: Database, clock: Clock, material_id: int) -> MaterialView:
    """The view of the material, in its own transaction."""
    now = clock.now()
    async with database.transaction() as db:
        return await material_view_in(db, now, material_id)


def add_material_routes(app: FastAPI, database: Database, outside: OutsideServices) -> None:
    @app.exception_handler(intake.Refusal)
    async def refuse(_: Request, refusal: intake.Refusal) -> JSONResponse:
        return JSONResponse({"detail": refusal.message}, status_code=refusal.status)

    async def start(
        kind: str, data: bytes, page_count: int, name: str, tasks: BackgroundTasks
    ) -> MaterialGiven:
        """Starts the reading of a new material, or continues the session that the learner has."""
        now = outside.clock.now()
        fingerprint = await asyncio.to_thread(fingerprint_of, kind, data)
        async with database.transaction() as db:
            learner = await lock_learner(db)
            material = await db.scalar(
                select(Material).where(
                    Material.learner_id == learner.id, Material.fingerprint == fingerprint
                )
            )
            given_before = material is not None
            if material is not None:
                material.archived_at = None
                # Only a failed reading starts again. After a refused split, the learner chooses.
                if state_of(material, now) != "failed":
                    return MaterialGiven(id=material.id, given_before=True)
                await claim_step(db, learner, now)
                await clear_session(db, material)
                material.status, material.step_started_at = "reading", now
            else:
                await claim_step(db, learner, now)
                material = Material(
                    learner_id=learner.id,
                    kind=kind,
                    fingerprint=fingerprint,
                    page_count=page_count,
                    status="reading",
                    created_at=now,
                    step_started_at=now,
                    session_name=name,
                )
                db.add(material)
                await db.flush()
        tasks.add_task(run_step, learner.id, material.id, now, partial(read, data))
        if given_before:
            tasks.add_task(delete_files, database, outside)
        return MaterialGiven(id=material.id, given_before=given_before)

    async def update_material(material_id: int, **values: str) -> None:
        async with database.transaction() as db:
            await db.execute(update(Material).where(Material.id == material_id).values(values))

    async def run_step(
        learner_id: int,
        material_id: int,
        started_at: datetime,
        work: Callable[[Material], Awaitable[State]],
        if_broken: State = "failed",
    ) -> None:
        """Runs the work of a step in the background, then saves the state and ends the step."""
        status = if_broken
        try:
            async with database.transaction() as db:
                material = await db.get_one(Material, material_id)
            status = await work(material)
        except replies.MaterialTooLong:
            log.warning("The material %d is too long for the model.", material_id)
            status = "too_long"
        except split.SplitRefused:
            log.warning("The model refused the split of the material %d.", material_id)
            status = "refused"
        except Exception:
            log.exception("Suro could not read the material %d.", material_id)
        finally:

            async def write() -> None:
                async with database.transaction() as db:
                    # The learner comes first in the order of the locks, as in a rename.
                    await end_step(db, learner_id, started_at)
                    # A repeated write can come after the learner gave a failed material again.
                    await db.execute(
                        update(Material)
                        .where(Material.id == material_id, Material.step_started_at == started_at)
                        .values(status=status)
                    )

            await save(
                write,
                log,
                retry="Suro could not end the step of the material %d. It tries again in %d s.",
                lost="The step of the material %d did not end. It expires by itself.",
                retry_args=(material_id,),
                lost_args=(material_id,),
            )

    async def read(data: bytes, material: Material) -> State:
        """Own copy and text layer, then the AI's part if Suro can read every page."""
        suffix, _ = FILE_TYPES[material.kind]
        copy_path = await outside.storage.save(f"material-{material.id}.{suffix}", data)
        await update_material(material.id, copy_path=copy_path)
        if material.kind == "text":
            pages = await text_layer.text_layer_of_text(data.decode())
        else:
            pages = await text_layer.text_layer_of_pdf(data)
        async with database.transaction() as db:
            db.add_all(
                Page(
                    material_id=material.id,
                    number=number,
                    text=page.text,
                    unreadable_reason=page.unreadable_reason,
                )
                for number, page in enumerate(pages, 1)
            )
        # The learner decides before anything is paid.
        if not any(page.readable for page in pages):
            return "unreadable"
        if any(page.unreadable_reason for page in pages):
            return "unreadable_pages"
        return await read_on(material, data, pages)

    async def read_after_pause(material: Material) -> State:
        if material.copy_path is None:
            raise RuntimeError(f"The material {material.id} has no own copy.")
        data = await outside.storage.load(material.copy_path)
        async with database.transaction() as db:
            rows = await db.scalars(
                select(Page).where(Page.material_id == material.id).order_by(Page.number)
            )
            pages = [text_layer.PageText(row.text, row.unreadable_reason) for row in rows]
        return await read_on(material, data, pages)

    async def read_on(material: Material, data: bytes, pages: list[text_layer.PageText]) -> State:
        """The AI's part of the step: upload once, the reading check, the split."""
        pasted_text = material.kind == "text"
        unreadable = {n for n, page in enumerate(pages, 1) if page.unreadable_reason}
        suffix, media_type = FILE_TYPES[material.kind]
        # The model never sees a page that the learner left out, and the numbers stay.
        if pasted_text:
            texts = ["" if page.unreadable_reason else page.text for page in pages]
            upload = (await asyncio.to_thread(intake.marked_pages, texts)).encode()
        elif unreadable:
            upload = await text_layer.blanked_pdf(data, unreadable)
        else:
            upload = data
        file_id = await outside.ai.upload(f"material-{material.id}.{suffix}", upload, media_type)
        await update_material(material.id, file_id=file_id)
        await reading.check_reading(
            database,
            outside,
            learner_id=material.learner_id,
            material_id=material.id,
            file_id=file_id,
            data=data,
            pages=pages,
            pasted_text=pasted_text,
        )
        return await split_up(material, file_id, unreadable)

    async def split_again(material: Material) -> State:
        """Only the split. The reading of the pages is saved, and it is not paid again."""
        if material.file_id is None:
            raise RuntimeError(f"The material {material.id} has no file at Anthropic.")
        async with database.transaction() as db:
            unreadable = await unreadable_pages(db, material.id)
        return await split_up(material, material.file_id, unreadable)

    async def split_up(material: Material, file_id: str, unreadable: set[int]) -> State:
        result = await split.split(
            database,
            outside,
            learner_id=material.learner_id,
            material_id=material.id,
            file_id=file_id,
            pasted_text=material.kind == "text",
        )
        broken = split.broken_rules(result, material.page_count, unreadable)
        kept = split.without_left_out(result, material.page_count, unreadable)
        async with database.transaction() as db:
            await save_split(db, material.id, kept, broken)
        return "ready"

    async def go_on(
        material_id: int,
        tasks: BackgroundTasks,
        work: Callable[[Material], Awaitable[State]],
        *,
        waits: State,
        refusal: str,
        status: Literal["reading", "splitting"] = "reading",
        if_broken: State = "failed",
    ) -> MaterialStarted:
        """Starts the next step of a material that waits for the learner in this state."""
        now = outside.clock.now()
        async with database.transaction() as db:
            learner = await lock_learner(db)
            material = await db.scalar(
                select(Material).where(
                    Material.id == material_id, Material.learner_id == learner.id
                )
            )
            if material is None:
                raise HTTPException(404, NO_MATERIAL)
            if state_of(material, now) != waits:
                raise HTTPException(409, refusal)
            await claim_step(db, learner, now)
            material.status = status
            material.step_started_at = now
        tasks.add_task(run_step, learner.id, material_id, now, work, if_broken)
        return MaterialStarted(id=material_id)

    @app.post(
        "/api/materials/{material_id}/continue",
        status_code=202,
        operation_id="continueMaterial",
        responses={status: {"model": Problem} for status in (404, 409, 429)},
    )
    async def continue_material(material_id: int, tasks: BackgroundTasks) -> MaterialStarted:
        """Reads on without the pages that Suro could not read."""
        return await go_on(
            material_id,
            tasks,
            read_after_pause,
            waits="unreadable_pages",
            refusal="Suro is not waiting for your decision on this material.",
        )

    @app.post(
        "/api/materials/{material_id}/split-again",
        status_code=202,
        operation_id="splitAgain",
        responses={status: {"model": Problem} for status in (404, 409, 429)},
    )
    async def try_split_again(material_id: int, tasks: BackgroundTasks) -> MaterialStarted:
        """Tries the split again after the model refused it."""
        return await go_on(
            material_id,
            tasks,
            split_again,
            waits="refused",
            refusal="Suro cannot try this material again now.",
            # The reading is paid, so the learner can still try only the split.
            status="splitting",
            if_broken="refused",
        )

    @app.post(
        "/api/materials/pdf",
        status_code=202,
        operation_id="givePdf",
        responses=REFUSALS,
    )
    async def give_pdf(
        file: Annotated[UploadFile, File()], tasks: BackgroundTasks
    ) -> MaterialGiven:
        data = await file.read(intake.SIZE_LIMIT + 1)
        page_count = await intake.pdf_pages(data)
        return await start("pdf", data, page_count, session_name.of_file(file.filename), tasks)

    @app.post(
        "/api/materials/text",
        status_code=202,
        operation_id="giveText",
        responses=REFUSALS,
    )
    async def give_text(pasted: PastedText, tasks: BackgroundTasks) -> MaterialGiven:
        page_count = intake.text_pages(pasted.text)
        name = session_name.of_text(pasted.text)
        return await start("text", pasted.text.encode(), page_count, name, tasks)

    @app.get(
        "/api/materials/{material_id}",
        operation_id="getMaterial",
        responses={404: {"model": Problem}},
    )
    async def get_material(material_id: int) -> MaterialView:
        return await material_view(database, outside.clock, material_id)
