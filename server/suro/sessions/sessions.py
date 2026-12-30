"""The learner's list of sessions, and what the learner does with a whole session."""

import logging
from datetime import datetime

from fastapi import BackgroundTasks, FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from suro.assessment.assessment_rules import complete_sessions
from suro.database import Database
from suro.material.material_view import State, state_of
from suro.material.materials import Problem, lock_learner, step_held
from suro.models import Learner, Material
from suro.outside import OutsideServices
from suro.sessions.deleting import delete_files, delete_session
from suro.sessions.session_name import NAME_LIMIT, one_line
from suro.teaching.teaching import BUSY
from suro.teaching.teaching_view import owned_material
from suro.tutor.tutor_reply import TutorReplies

log = logging.getLogger(__name__)

NOT_DELETED = "Suro could not delete this session. Try again."
NO_NAME = "The name is empty. Write a name first."
TOO_LONG_NAME = (
    413,
    f"This name is longer than {NAME_LIMIT} characters. Write a shorter name.",
)


class SessionView(BaseModel):
    # The number of its material.
    id: int
    session_name: str
    state: State
    archived: bool
    # The learner explained every concept in the final assessment, or after it.
    complete: bool
    created_at: datetime


class NewName(BaseModel):
    name: str


class Archived(BaseModel):
    # False brings the session back.
    archived: bool


async def sessions_of(db: AsyncSession, now: datetime) -> list[SessionView]:
    """Every session of the learner, the newest first."""
    materials = await db.scalars(
        select(Material)
        .join(Learner, Learner.id == Material.learner_id)
        .where(Learner.spends_owner_budget)
        .order_by(Material.created_at.desc(), Material.id.desc())
    )
    complete = await complete_sessions(db)
    return [
        SessionView(
            id=material.id,
            session_name=material.session_name,
            state=state_of(material, now),
            archived=material.archived_at is not None,
            complete=material.id in complete,
            created_at=material.created_at,
        )
        for material in materials
    ]


def add_session_routes(
    app: FastAPI, database: Database, outside: OutsideServices, replies: TutorReplies
) -> None:
    """Each route replies with the whole list, so that the screen asks for nothing more."""

    @app.get("/api/materials", operation_id="listSessions")
    async def list_sessions() -> list[SessionView]:
        async with database.transaction() as db:
            return await sessions_of(db, outside.clock.now())

    @app.post(
        "/api/materials/{material_id}/name",
        operation_id="renameSession",
        responses={status: {"model": Problem} for status in (400, 404, 413)},
    )
    async def rename_session(material_id: int, body: NewName) -> list[SessionView]:
        """The learner names the session, also while Suro reads its material."""
        name = one_line(body.name)
        if not name:
            raise HTTPException(400, NO_NAME)
        if len(name) > NAME_LIMIT:
            raise HTTPException(*TOO_LONG_NAME)
        async with database.transaction() as db:
            material = await owned_material(db, await lock_learner(db), material_id)
            material.session_name, material.renamed = name, True
            return await sessions_of(db, outside.clock.now())

    @app.post(
        "/api/materials/{material_id}/archived",
        operation_id="archiveSession",
        responses={404: {"model": Problem}},
    )
    async def archive_session(material_id: int, body: Archived) -> list[SessionView]:
        """Puts the session in the archive, or brings it back. It keeps everything."""
        now = outside.clock.now()
        async with database.transaction() as db:
            material = await owned_material(db, await lock_learner(db), material_id)
            material.archived_at = now if body.archived else None
            return await sessions_of(db, now)

    @app.delete(
        "/api/materials/{material_id}",
        operation_id="deleteSession",
        responses={status: {"model": Problem} for status in (409, 503)},
    )
    async def remove_session(material_id: int, tasks: BackgroundTasks) -> list[SessionView]:
        """Deletes the session. One that is gone already gives the same reply."""
        now = outside.clock.now()
        is_deleted = False
        try:
            async with database.transaction() as db:
                learner = await lock_learner(db)
                material = await db.get(Material, material_id)
                if material is not None and material.learner_id == learner.id:
                    # A step saves rows and uploads files.
                    if step_held(learner, now):
                        raise HTTPException(409, BUSY)
                    await delete_session(db, material)
                    is_deleted = True
                shown = await sessions_of(db, now)
        except SQLAlchemyError, OSError:
            # An OSError is a database that does not answer.
            log.exception("Suro could not delete the session %d.", material_id)
            raise HTTPException(503, NOT_DELETED) from None
        if is_deleted:
            # It can hold the learner's words. After the commit: a session that stays keeps them.
            replies.failed.pop(material_id, None)
        tasks.add_task(delete_files, database, outside)
        return shown
