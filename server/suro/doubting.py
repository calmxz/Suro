"""The check for doubted statements of an objective, and the save of every doubt.

The check runs once for an objective, before the tutor's first call. It decides nothing yet, so a
failed check never stops the teaching: see ADR 0016.
"""

import asyncio
import logging
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from suro import doubt_check, tutor
from suro.database import Database
from suro.ledger import ask
from suro.models import DoubtCheck, DoubtedStatement, TutorConversation
from suro.outside import OutsideServices

log = logging.getLogger(__name__)

# Seconds between the tries to save a check, when the database fails.
SAVE_RETRY_WAITS = (1, 2, 4)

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
                pages.file_id, pages.numbers, pages.own, pasted_text=pages.pasted_text
            ),
            learner_id=pages.learner_id,
            material_id=pages.material_id,
        )
        result = doubt_check.read(reply)
    except Exception:
        # The check runs again at the next start.
        log.exception("The check of the objective %d failed.", pages.objective_id)
        return
    if isinstance(result, str):
        log.warning("The check of the objective %d gave no doubts: %s.", pages.objective_id, result)
    await _save(database, outside, pages, result)


async def _save(
    database: Database,
    outside: OutsideServices,
    pages: PagesToCheck,
    result: doubt_check.CheckReply | doubt_check.CheckFailure,
) -> None:
    """Saves the check and its doubts on the objective's own pages. It never raises."""
    own: list[tutor.Doubt] = []
    if isinstance(result, doubt_check.CheckReply):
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
            failure = result if isinstance(result, str) else None
            db.add(DoubtCheck(objective_id=pages.objective_id, failure=failure, created_at=now))
            db.add_all(statements(pages.material_id, pages.objective_id, "check", own, now))

    waits = iter(SAVE_RETRY_WAITS)
    while True:
        try:
            await write()
            return
        except Exception:
            if (wait := next(waits, None)) is None:
                log.exception("Suro lost the check of the objective %d.", pages.objective_id)
                return
            log.warning("Suro could not save a check. It tries again in %d s.", wait, exc_info=True)
            await asyncio.sleep(wait)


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


def tutor_marks(
    conversation: TutorConversation, doubts: list[tutor.Doubt], now: datetime
) -> list[DoubtedStatement]:
    """The rows of the statements that the tutor marked in one reply."""
    return statements(conversation.material_id, conversation.objective_id, "tutor", doubts, now)
