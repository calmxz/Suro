"""The owner gives a material, and Suro reads it into objectives in a background step."""

import logging
from datetime import datetime, timedelta
from typing import Annotated, Any, Literal, cast

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from suro import intake, split
from suro.database import Database
from suro.ledger import OWNER_BUDGET, next_reset, owner_spending
from suro.models import BuildsOn, Concept, Learner, Material, Objective, QuizQuestion
from suro.outside import CALL_TIME_LIMIT, OutsideServices

log = logging.getLogger(__name__)

# A step that a server stop cut off ends by itself after this time.
STEP_EXPIRY = timedelta(hours=1)
assert STEP_EXPIRY > CALL_TIME_LIMIT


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


State = Literal["reading", "failed", "too_long", "ready"]


class MaterialView(BaseModel):
    id: int
    state: State
    session_name: str | None
    objectives: list[ObjectiveView]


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
                # A page outside the material does not fit the column. The broken rule names it.
                pages=[page for page in c.pages if 1 <= page <= material.page_count],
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


def add_material_routes(app: FastAPI, database: Database, outside: OutsideServices) -> None:
    @app.exception_handler(intake.Refusal)
    async def refuse(_: Request, refusal: intake.Refusal) -> JSONResponse:
        return JSONResponse({"detail": refusal.message}, status_code=refusal.status)

    async def start(kind: str, data: bytes, page_count: int, tasks: BackgroundTasks) -> int:
        now = outside.clock.now()
        async with database.transaction() as db:
            # The lock makes a second request wait here until the first one has its step.
            learner = await db.scalar(
                select(Learner).where(Learner.spends_owner_budget).with_for_update()
            )
            if learner is None:
                raise RuntimeError("The database has no owner's learner.")
            if await owner_spending(db, now) >= OWNER_BUDGET:
                raise HTTPException(
                    429,
                    "Suro has used its budget for this month. "
                    f"It can read a new material again on {next_reset(now):%d %B %Y}.",
                )
            if learner.step_started_at and now - learner.step_started_at < STEP_EXPIRY:
                raise HTTPException(
                    409,
                    "Suro is still working on your other material. "
                    "Wait until it is done, then try again.",
                )
            learner.step_started_at = now
            material = Material(
                learner_id=learner.id,
                kind=kind,
                page_count=page_count,
                status="reading",
                created_at=now,
            )
            db.add(material)
            await db.flush()
        tasks.add_task(read, learner.id, material.id, now, data)
        return material.id

    async def read(learner_id: int, material_id: int, started_at: datetime, data: bytes) -> None:
        """The step: own copy, upload, split, save. Each wait is outside a transaction."""
        status: State = "failed"
        try:
            async with database.transaction() as db:
                material = await db.get_one(Material, material_id)
            pasted_text = material.kind == "text"
            name = f"material-{material_id}.{'txt' if pasted_text else 'pdf'}"
            copy_path = await outside.storage.save(name, data)
            async with database.transaction() as db:
                await db.execute(
                    update(Material).where(Material.id == material_id).values(copy_path=copy_path)
                )
            upload = intake.with_page_markers(data.decode()).encode() if pasted_text else data
            media_type = "text/plain" if pasted_text else "application/pdf"
            file_id = await outside.ai.upload(name, upload, media_type)
            async with database.transaction() as db:
                await db.execute(
                    update(Material).where(Material.id == material_id).values(file_id=file_id)
                )
            result = await split.split(
                database,
                outside,
                learner_id=learner_id,
                material_id=material_id,
                file_id=file_id,
                pasted_text=pasted_text,
            )
            broken = split.broken_rules(result, material.page_count)
            async with database.transaction() as db:
                await save_split(db, material_id, result, broken)
            status = "ready"
        except split.MaterialTooLong:
            log.warning("The material %d is too long for the model.", material_id)
            status = "too_long"
        except Exception:
            log.exception("Suro could not read the material %d.", material_id)
        finally:
            async with database.transaction() as db:
                if status != "ready":
                    await db.execute(
                        update(Material).where(Material.id == material_id).values(status=status)
                    )
                await db.execute(
                    update(Learner)
                    .where(Learner.id == learner_id, Learner.step_started_at == started_at)
                    .values(step_started_at=None)
                )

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
                raise HTTPException(404, "Suro has no material with this number.")
            rows = (
                await db.execute(
                    select(Objective, Concept)
                    .outerjoin(Concept, Concept.objective_id == Objective.id)
                    .where(Objective.material_id == material_id)
                    .order_by(Objective.position, Concept.position)
                )
            ).all()
        state = cast("State", material.status)
        if state == "reading" and now - material.created_at >= STEP_EXPIRY:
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
        )
