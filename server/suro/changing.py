"""One request of the learner to change the objectives, in a background step.

The request claims the learner's step. The step makes one AI call, saves the new objectives or why
there are none, and ends.
"""

import logging
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select

from suro import objective_change
from suro.database import Database
from suro.ledger import ask
from suro.materials import end_step
from suro.models import ChangeFailure, Concept, Material, Objective, Page, QuizQuestion
from suro.objective_change import Changed, Declined
from suro.objective_saving import save_change
from suro.outside import OutsideServices
from suro.saving import Lost, save
from suro.tutor_queries import objectives_of

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class ChangeRequest:
    learner_id: int
    material_id: int
    started_at: datetime
    text: str


async def _ask(
    database: Database, outside: OutsideServices, request: ChangeRequest
) -> Changed | Declined | ChangeFailure:
    """The AI call. It raises when the call has no reply, or a reply that code cannot use."""
    async with database.transaction() as db:
        material = await db.get_one(Material, request.material_id)
        entries = await objectives_of(db, material.id)
        questions: dict[int, list[QuizQuestion]] = {}
        for question in await db.scalars(
            select(QuizQuestion)
            .join(Concept, Concept.id == QuizQuestion.concept_id)
            .join(Objective, Objective.id == Concept.objective_id)
            .where(Objective.material_id == material.id)
            .order_by(QuizQuestion.position)
        ):
            questions.setdefault(question.concept_id, []).append(question)
        left_out = set(
            await db.scalars(
                select(Page.number).where(
                    Page.material_id == material.id, Page.unreadable_reason.is_not(None)
                )
            )
        )
    if material.file_id is None:
        raise RuntimeError(f"The material {material.id} has no file at Anthropic.")
    current = objective_change.numbered(entries, questions)
    reply = await ask(
        database,
        outside,
        objective_change.request(
            material.file_id, current, request.text, pasted_text=material.kind == "text"
        ),
        learner_id=request.learner_id,
        material_id=material.id,
    )
    result = objective_change.read(reply)
    if isinstance(result, objective_change.ChangeReply):
        return objective_change.changed(result, current, material.page_count, left_out)
    return result


async def run_change(database: Database, outside: OutsideServices, request: ChangeRequest) -> None:
    """Runs the request, saves its result, and ends the step."""
    result: Changed | Declined | ChangeFailure = "broken"
    try:
        result = await _ask(database, outside, request)
    except Exception:
        log.exception("Suro could not change the objectives of %d.", request.material_id)
    finally:
        # A change that the database refuses leaves the objectives as they were, and says so.
        if not await _save(database, request, result) and isinstance(result, Changed):
            await _save(database, request, "broken")


async def _save(
    database: Database, request: ChangeRequest, result: Changed | Declined | ChangeFailure
) -> bool:
    """Saves the result and ends the step in one transaction, and says whether it could."""

    async def write() -> None:
        async with database.transaction() as db:
            # The learner comes first in the order of the locks.
            await end_step(db, request.learner_id, request.started_at)
            material = await db.get_one(Material, request.material_id, with_for_update=True)
            # A commit can succeed and still report a failure. Then the result is saved already.
            if material.change_state != "running":
                return
            if isinstance(result, Changed):
                await save_change(db, material.id, result)
                material.change_state, material.broken_rules = "changed", result.broken_rules
            elif isinstance(result, Declined):
                material.change_state, material.change_reason = "declined", result.reason
            else:
                material.change_state = result

    saved = await save(
        write,
        log,
        retry="Suro could not save a change of the objectives. It tries again in %d s.",
        lost="Suro lost a change of the objectives of the material %d.",
        lost_args=(request.material_id,),
    )
    return not isinstance(saved, Lost)
