"""The check for doubted statements of an objective, and the save of every doubt.

The check runs once for an objective, beside the tutor's first call, or beside
the quiz of an objective that the learner knows. It decides nothing yet, so a
failed check never stops the teaching: see ADR 0016.
"""

import asyncio
import logging
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from suro.database import Database
from suro.doubt import doubt_check
from suro.ledger import ask
from suro.models import DoubtCheck, DoubtedStatement, Material, Objective
from suro.outside import BROKEN_OFF, OutsideServices
from suro.saving import save
from suro.tutor import tutor

log = logging.getLogger(__name__)

# The pages that a Postgres integer holds. A page outside them would make the database refuse
# the save of a paid reply.
PAGE_RANGE = range(1, 2**31)


@dataclass(frozen=True)
class PagesToCheck:
    learner_id: int
    material_id: int
    objective_id: int
    file_id: str
    # The pages of the material that the file holds, in the order of the file.
    numbers: list[int]
    # The readable pages of the objective's own concepts. The other pages are context only.
    own: list[int]
    pasted_text: bool
    scans: list[int]


async def check(database: Database, outside: OutsideServices, pages: PagesToCheck) -> None:
    """Checks the pages, unless the objective has a check. Only a cancellation can escape."""
    if not pages.own:
        return
    try:
        async with database.transaction() as db:
            if await db.get(DoubtCheck, pages.objective_id) is not None:
                return
        reply = await ask(
            database,
            outside,
            doubt_check.request(
                pages.file_id,
                pages.numbers,
                pages.own,
                pasted_text=pages.pasted_text,
                scans=pages.scans,
            ),
            learner_id=pages.learner_id,
            material_id=pages.material_id,
            after_refusal="went_on",
            objective_id=pages.objective_id,
        )
        if reply.stop_reason == BROKEN_OFF:
            # A reply that broke off counts as no reply. The check runs again at the next start, if there is one.
            log.warning("The check of the objective %d broke off.", pages.objective_id)
            return
        result = doubt_check.read(reply)
    except Exception:
        # The check runs again at the next start, if there is one.
        log.exception("The check of the objective %d failed.", pages.objective_id)
        return
    await _save(database, outside, pages, result)


class DoubtChecks:
    def __init__(self, database: Database, outside: OutsideServices):
        self.database = database
        self.outside = outside
        # The checks in progress, by objective. A task with no reference can be collected before
        # it ends.
        self.running: dict[int, asyncio.Task[None]] = {}

    def start(self, pages: PagesToCheck) -> None:
        """Starts the check in a task of its own, unless one runs for the objective."""
        if pages.objective_id in self.running:
            return
        task = asyncio.create_task(check(self.database, self.outside, pages), name=doubt_check.JOB)
        self.running[pages.objective_id] = task
        task.add_done_callback(lambda _: self.running.pop(pages.objective_id))


async def _save(
    database: Database,
    outside: OutsideServices,
    pages: PagesToCheck,
    result: doubt_check.CheckReply | doubt_check.CheckFailure,
) -> None:
    """Saves the check and its doubts on the objective's own pages. It never raises."""
    if isinstance(result, str):
        log.warning("The check of the objective %d gave no doubts: %s.", pages.objective_id, result)
        failure, own = result, []
    else:
        failure = None
        own = [d for d in result.doubted_statements if d.page in pages.own]
        if dropped := len(result.doubted_statements) - len(own):
            log.warning(
                "The check of the objective %d named %d doubts on pages that are not its own.",
                pages.objective_id,
                dropped,
            )

    async def write() -> None:
        now = outside.clock.now()
        async with database.transaction() as db:
            # A commit can succeed and still report a failure. Then the check is saved already.
            if await db.get(DoubtCheck, pages.objective_id) is not None:
                return
            # After a failed start, the learner can change the objectives while the check runs. The
            # material comes first in the order of the locks, as in the save of a change.
            if await db.get(Material, pages.material_id, with_for_update=True) is None:
                # The learner deleted the session during the check.
                return
            if await db.get(Objective, pages.objective_id) is None:
                log.warning("A change replaced the objective %d of a check.", pages.objective_id)
                return
            db.add(DoubtCheck(objective_id=pages.objective_id, failure=failure, created_at=now))
            db.add_all(statements(pages.material_id, pages.objective_id, "check", own, now))

    await save(
        write,
        log,
        retry="Suro could not save a check. It tries again in %d s.",
        lost="Suro lost the check of the objective %d.",
        lost_args=(pages.objective_id,),
    )


def statements(
    material_id: int,
    objective_id: int,
    named_by: str,
    doubts: Iterable[tutor.Doubt],
    now: datetime,
) -> list[DoubtedStatement]:
    return [
        DoubtedStatement(
            material_id=material_id,
            objective_id=objective_id,
            named_by=named_by,
            page=doubt.page,
            statement=doubt.statement,
            created_at=now,
        )
        for doubt in doubts
        if doubt.page in PAGE_RANGE
    ]
