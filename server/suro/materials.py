"""The owner gives a material, and Suro reads it into objectives in a background step."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from functools import partial
from typing import Annotated, Any, Literal, cast

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from suro import intake, reading, replies, split, text_layer
from suro.database import Database
from suro.ledger import OWNER_BUDGET, next_reset, owner_spending
from suro.models import BuildsOn, Concept, Learner, Material, Objective, Page, QuizQuestion
from suro.outside import CALL_TIME_LIMIT, OutsideServices

log = logging.getLogger(__name__)

# A step that a server stop cut off ends by itself after this time.
STEP_EXPIRY = timedelta(hours=2)
# A step makes up to three AI calls: the reading check, the second reading, and the split.
assert STEP_EXPIRY > 3 * CALL_TIME_LIMIT
# Seconds between the tries to end a step, when the database fails.
END_RETRY_WAITS = (1, 2, 4)


class Problem(BaseModel):
    detail: str


class PastedText(BaseModel):
    text: str


class MaterialStarted(BaseModel):
    id: int


class ConceptView(BaseModel):
    name: str


class ObjectiveView(BaseModel):
    title: str
    concepts: list[ConceptView]


State = Literal["reading", "failed", "too_long", "unreadable", "unreadable_pages", "ready"]


class UnreadablePage(BaseModel):
    number: int
    reason: text_layer.Reason


class MaterialView(BaseModel):
    id: int
    state: State
    session_name: str | None
    objectives: list[ObjectiveView]
    # The pages that Suro could not read. It does not teach or check them.
    unreadable_pages: list[UnreadablePage]


NO_MATERIAL = "Suro has no material with this number."

# The suffix and the media type of a file of each kind of material.
FILE_TYPES = {"pdf": ("pdf", "application/pdf"), "text": ("txt", "text/plain")}

REFUSALS: dict[int | str, dict[str, Any]] = {
    status: {"model": Problem} for status in (400, 409, 413, 429)
}


async def save_split(
    db: AsyncSession, material_id: int, result: split.Split, broken: list[str]
) -> None:
    material = await db.get_one(Material, material_id)
    material.session_name = result.session_name
    material.conflicts = result.conflicts
    material.broken_rules = broken
    material.status = "ready"
    # The ids O1 and C1 of the model only resolve the references.
    concept_ids: dict[str, int] = {}
    objectives = []
    for position, o in enumerate(result.objectives):
        objective = Objective(
            material_id=material_id, position=position, title=o.title, from_material=o.from_material
        )
        db.add(objective)
        await db.flush()
        objectives.append(objective)
        for concept_position, c in enumerate(o.concepts):
            concept = Concept(
                objective_id=objective.id,
                position=concept_position,
                name=c.name,
                kind=c.kind,
                pages=c.pages,
                quote=c.quote,
            )
            db.add(concept)
            await db.flush()
            # A reference to an id that two concepts share goes to the first one.
            concept_ids.setdefault(c.id, concept.id)
            db.add_all(
                QuizQuestion(
                    concept_id=concept.id,
                    position=question_position,
                    type=q.type,
                    question=q.question,
                    short_answer=q.short_answer,
                    mastery_criterion=q.mastery_criterion,
                )
                for question_position, q in enumerate(c.questions)
            )
    for objective, o in zip(objectives, result.objectives, strict=True):
        db.add_all(
            BuildsOn(objective_id=objective.id, concept_id=concept_ids[i])
            for i in set(o.builds_on) & concept_ids.keys()
        )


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


def add_material_routes(app: FastAPI, database: Database, outside: OutsideServices) -> None:
    @app.exception_handler(intake.Refusal)
    async def refuse(_: Request, refusal: intake.Refusal) -> JSONResponse:
        return JSONResponse({"detail": refusal.message}, status_code=refusal.status)

    async def start(kind: str, data: bytes, page_count: int, tasks: BackgroundTasks) -> int:
        now = outside.clock.now()
        async with database.transaction() as db:
            learner = await lock_learner(db)
            await claim_step(db, learner, now)
            material = Material(
                learner_id=learner.id,
                kind=kind,
                page_count=page_count,
                status="reading",
                created_at=now,
                step_started_at=now,
            )
            db.add(material)
            await db.flush()
        tasks.add_task(run_step, learner.id, material.id, now, partial(read, data))
        return material.id

    async def update_material(material_id: int, **values: str) -> None:
        async with database.transaction() as db:
            await db.execute(update(Material).where(Material.id == material_id).values(values))

    async def run_step(
        learner_id: int,
        material_id: int,
        started_at: datetime,
        work: Callable[[Material], Awaitable[State]],
    ) -> None:
        """Runs the work of a step in the background, then saves the state and ends the step."""
        status: State = "failed"
        try:
            async with database.transaction() as db:
                material = await db.get_one(Material, material_id)
            status = await work(material)
        except replies.MaterialTooLong:
            log.warning("The material %d is too long for the model.", material_id)
            status = "too_long"
        except Exception:
            log.exception("Suro could not read the material %d.", material_id)
        finally:
            waits = iter(END_RETRY_WAITS)
            while True:
                try:
                    async with database.transaction() as db:
                        await db.execute(
                            update(Material).where(Material.id == material_id).values(status=status)
                        )
                        await end_step(db, learner_id, started_at)
                    break
                except Exception:
                    if (wait := next(waits, None)) is None:
                        log.exception(
                            "The step of the material %d did not end. It expires by itself.",
                            material_id,
                        )
                        break
                    log.warning(
                        "Suro could not end the step of the material %d. It tries again in %d s.",
                        material_id,
                        wait,
                        exc_info=True,
                    )
                    await asyncio.sleep(wait)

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
        result = await split.split(
            database,
            outside,
            learner_id=material.learner_id,
            material_id=material.id,
            file_id=file_id,
            pasted_text=pasted_text,
        )
        broken = split.broken_rules(result, material.page_count, unreadable)
        kept = split.without_left_out(result, material.page_count, unreadable)
        async with database.transaction() as db:
            await save_split(db, material.id, kept, broken)
        return "ready"

    @app.post(
        "/api/materials/{material_id}/continue",
        status_code=202,
        operation_id="continueMaterial",
        responses={status: {"model": Problem} for status in (404, 409, 429)},
    )
    async def continue_material(material_id: int, tasks: BackgroundTasks) -> MaterialStarted:
        """Reads on without the pages that Suro could not read."""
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
            if material.status != "unreadable_pages":
                raise HTTPException(409, "Suro is not waiting for your decision on this material.")
            await claim_step(db, learner, now)
            material.status = "reading"
            material.step_started_at = now
        tasks.add_task(run_step, learner.id, material_id, now, read_after_pause)
        return MaterialStarted(id=material_id)

    @app.post(
        "/api/materials/pdf",
        status_code=202,
        operation_id="givePdf",
        responses=REFUSALS,
    )
    async def give_pdf(
        file: Annotated[UploadFile, File()], tasks: BackgroundTasks
    ) -> MaterialStarted:
        data = await file.read(intake.SIZE_LIMIT + 1)
        page_count = await intake.pdf_pages(data)
        return MaterialStarted(id=await start("pdf", data, page_count, tasks))

    @app.post(
        "/api/materials/text",
        status_code=202,
        operation_id="giveText",
        responses=REFUSALS,
    )
    async def give_text(pasted: PastedText, tasks: BackgroundTasks) -> MaterialStarted:
        page_count = intake.text_pages(pasted.text)
        return MaterialStarted(id=await start("text", pasted.text.encode(), page_count, tasks))

    @app.get(
        "/api/materials/{material_id}",
        operation_id="getMaterial",
        responses={404: {"model": Problem}},
    )
    async def get_material(material_id: int) -> MaterialView:
        now = outside.clock.now()
        async with database.transaction() as db:
            material = await db.scalar(
                select(Material)
                .join(Learner, Learner.id == Material.learner_id)
                .where(Material.id == material_id, Learner.spends_owner_budget)
            )
            if material is None:
                raise HTTPException(404, NO_MATERIAL)
            rows = (
                await db.execute(
                    select(Objective, Concept)
                    .outerjoin(Concept, Concept.objective_id == Objective.id)
                    .where(Objective.material_id == material_id)
                    .order_by(Objective.position, Concept.position)
                )
            ).all()
            unreadable = (
                await db.execute(
                    select(Page.number, Page.unreadable_reason)
                    .where(Page.material_id == material_id, Page.unreadable_reason.is_not(None))
                    .order_by(Page.number)
                )
            ).all()
        state = cast("State", material.status)
        if state == "reading" and now - material.step_started_at >= STEP_EXPIRY:
            state = "failed"
        objectives: dict[int, ObjectiveView] = {}
        for objective, concept in rows:
            view = objectives.setdefault(
                objective.id, ObjectiveView(title=objective.title, concepts=[])
            )
            if concept is not None:
                view.concepts.append(ConceptView(name=concept.name))
        return MaterialView(
            id=material.id,
            state=state,
            session_name=material.session_name,
            objectives=list(objectives.values()),
            unreadable_pages=[
                UnreadablePage(number=number, reason=reason)
                for number, reason in unreadable
                if reason is not None
            ],
        )
