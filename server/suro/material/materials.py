"""The owner gives a material, and Suro reads it into objectives in a background step."""

import asyncio
import hashlib
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from functools import partial
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import case, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from suro import replies
from suro.database import Database, undo_if_commit_fails
from suro.ledger import OWNER_BUDGET, next_reset, owner_spending
from suro.material import intake, photos, split
from suro.material.material_reading import MaterialReader
from suro.material.material_view import (
    NO_MATERIAL,
    STEP_EXPIRY,
    MaterialView,
    State,
    material_view,
    state_of,
)
from suro.models import Learner, Material
from suro.outside import OutsideServices
from suro.saving import save
from suro.sessions import session_name
from suro.sessions.deleting import clear_session, delete_files
from suro.tutor.tutor_queries import has_readable_pages

log = logging.getLogger(__name__)


class Problem(BaseModel):
    detail: str


class PastedText(BaseModel):
    text: str


class Continue(BaseModel):
    # The model reads the pages with no text as pictures. Without it, Suro leaves them out.
    use_as_pictures: bool = False


class MaterialStarted(BaseModel):
    id: int


class MaterialGiven(MaterialStarted):
    # The learner gave this material before, so its session goes on.
    given_before: bool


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


NOTHING_LEFT = "Without these pages, Suro has nothing to teach. Use them as pictures instead."
BUSY_READING = (
    "Suro is still working on your other material. Wait until it is done, then try again."
)


def step_held(learner: Learner, now: datetime) -> bool:
    """The learner has a step that started and has not expired yet."""
    return learner.step_started_at is not None and now - learner.step_started_at < STEP_EXPIRY


async def budget_used_up(db: AsyncSession, now: datetime) -> bool:
    return await owner_spending(db, now) >= OWNER_BUDGET


async def check_budget(db: AsyncSession, now: datetime, *, used_up: str) -> None:
    """Refuses a paid call when the owner's budget of the month is used up."""
    if await budget_used_up(db, now):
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
    """Checks the limits and records the start of a step, in the caller's transaction.

    When the commit of that transaction fails, its step ends, also if the claim was saved.
    """
    await check_budget(db, now, used_up=used_up)
    if step_held(learner, now):
        raise HTTPException(409, busy)
    learner.step_started_at = now
    undo_if_commit_fails(db, partial(_undo_claim, learner_id=learner.id, started_at=now))


async def _undo_claim(db: AsyncSession, *, learner_id: int, started_at: datetime) -> None:
    """Ends the step that started at this time, if it was saved, and lets its material expire.

    No task works on the step. Otherwise the material would show that Suro works, for 2 hours.
    """
    # Postgres can still work on the commit that failed for Suro. The lock waits for its end.
    await lock_learner(db)
    await end_step(db, learner_id, started_at)
    await db.execute(
        update(Material)
        .where(Material.learner_id == learner_id, Material.step_started_at == started_at)
        .values(step_started_at=started_at - STEP_EXPIRY)
    )


async def end_step(db: AsyncSession, learner_id: int, started_at: datetime) -> None:
    """Ends the learner's step, if it is still the one that started at this time."""
    await db.execute(
        update(Learner)
        .where(Learner.id == learner_id, Learner.step_started_at == started_at)
        .values(step_started_at=None)
    )


def fingerprint_of(kind: str, data: bytes) -> str:
    """The mark by which Suro recognizes a material. The kind counts: a text can have the bytes
    of a PDF."""
    return f"{kind}:{hashlib.sha256(data).hexdigest()}"


def add_material_routes(app: FastAPI, database: Database, outside: OutsideServices) -> None:
    reader = MaterialReader(database, outside)

    @app.exception_handler(intake.Refusal)
    async def refuse(_: Request, refusal: intake.Refusal) -> JSONResponse:
        return JSONResponse({"detail": refusal.message}, status_code=refusal.status)

    async def start(
        kind: str,
        data: bytes,
        page_count: int,
        name: str,
        tasks: BackgroundTasks,
        *,
        fingerprint: str | None = None,
    ) -> MaterialGiven:
        """Starts the reading of a new material, or continues the session that the learner has."""
        now = outside.clock.now()
        if fingerprint is None:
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
                # A failed reading starts again, and so does a PDF with no readable page, because it
                # can be from before the OCR. After a split that did not end, the learner chooses.
                state = state_of(material, now)
                if state != "failed" and (state, kind) != ("unreadable", "pdf"):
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
        tasks.add_task(run_step, learner.id, material.id, now, partial(reader.read, data))
        if given_before:
            tasks.add_task(delete_files, database, outside)
        return MaterialGiven(id=material.id, given_before=given_before)

    async def run_step(
        learner_id: int,
        material_id: int,
        started_at: datetime,
        work: Callable[[Material], Awaitable[State]],
    ) -> None:
        """Runs the work of a step in the background, then saves the state and ends the step.

        When the work breaks, the saved status tells what is left to do. Once the pages are read,
        the learner can try only the split again.
        """
        status: State | None = None
        material: Material | None = None
        try:
            async with database.transaction() as db:
                material = await db.get_one(Material, material_id)
            status = await work(material)
        except replies.MaterialTooLong as error:
            log.warning("The material %d is too long: %s.", material_id, error)
            status = "too_long"
        except split.SplitRefused:
            log.warning("The model refused the split of the material %d.", material_id)
            status = "refused"
        except Exception:
            log.exception("The step of the material %d broke.", material_id)
        finally:

            async def write() -> None:
                async with database.transaction() as db:
                    # The learner comes first in the order of the locks, as in a rename.
                    await end_step(db, learner_id, started_at)
                    # The record that the pages are read can be lost, but this step still knows it.
                    is_read = material is not None and material.status == "splitting"
                    # A repeated write finds the state of the first one, and a split that is saved
                    # is "ready". Both stay.
                    if_broken = case(
                        (Material.status == "reading", "refused" if is_read else "failed"),
                        (Material.status == "splitting", "refused"),
                        else_=Material.status,
                    )
                    # A repeated write can come after the learner gave a failed material again.
                    await db.execute(
                        update(Material)
                        .where(Material.id == material_id, Material.step_started_at == started_at)
                        .values(status=status or if_broken)
                    )

            await save(
                write,
                log,
                retry="Suro could not end the step of the material %d. It tries again in %d s.",
                lost="The step of the material %d did not end. It expires by itself.",
                retry_args=(material_id,),
                lost_args=(material_id,),
            )

    async def go_on(
        material_id: int,
        tasks: BackgroundTasks,
        work: Callable[[Material], Awaitable[State]],
        *,
        waits: State,
        refusal: str,
        status: Literal["reading", "splitting"] = "reading",
        needs_readable_page: bool = False,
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
            if needs_readable_page and not await has_readable_pages(db, material_id):
                raise HTTPException(409, NOTHING_LEFT)
            await claim_step(db, learner, now)
            material.status = status
            material.step_started_at = now
        tasks.add_task(run_step, learner.id, material_id, now, work)
        return MaterialStarted(id=material_id)

    @app.post(
        "/api/materials/{material_id}/continue",
        status_code=202,
        operation_id="continueMaterial",
        responses={status: {"model": Problem} for status in (404, 409, 429)},
    )
    async def continue_material(
        material_id: int, tasks: BackgroundTasks, choice: Continue | None = None
    ) -> MaterialStarted:
        """Reads on without the pages that Suro could not read, or with them as pictures."""
        use_as_pictures = choice is not None and choice.use_as_pictures
        return await go_on(
            material_id,
            tasks,
            partial(reader.read_after_pause, use_as_pictures=use_as_pictures),
            waits="unreadable_pages",
            refusal="Suro is not waiting for your decision on this material.",
            needs_readable_page=not use_as_pictures,
        )

    @app.post(
        "/api/materials/{material_id}/split-again",
        status_code=202,
        operation_id="splitAgain",
        responses={status: {"model": Problem} for status in (404, 409, 429)},
    )
    async def try_split_again(material_id: int, tasks: BackgroundTasks) -> MaterialStarted:
        """Tries only the split again."""
        return await go_on(
            material_id,
            tasks,
            reader.split_again,
            waits="refused",
            refusal="Suro cannot try this material again now.",
            # The reading is paid, so the learner can still try only the split.
            status="splitting",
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
        "/api/materials/photos",
        status_code=202,
        operation_id="givePhotos",
        responses=REFUSALS,
    )
    async def give_photos(
        files: Annotated[list[UploadFile], File()], tasks: BackgroundTasks
    ) -> MaterialGiven:
        given = [await file.read() for file in files]
        data = await photos.pdf_of(given)
        # The bytes of the PDF change each time, so the photos give the fingerprint.
        fingerprint = await asyncio.to_thread(photos.fingerprint_of, given)
        return await start("pdf", data, len(given), "Photos", tasks, fingerprint=fingerprint)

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
