"""What the learner app gets about a material: its state, what Suro does with it, and its parts."""

from datetime import datetime, timedelta
from typing import Literal, cast

from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from suro.database import Database
from suro.material import photos, text_layer
from suro.material.page_ocr import OCR_TIME_LIMIT
from suro.models import Learner, Material, Page
from suro.outside import CALL_TIME_LIMIT, Clock
from suro.review.review_view import ChangeView, ObjectiveView, change_view, review_objectives
from suro.tutor.tutor import PracticeType

# A step that a server stop cut off ends by itself after this time.
STEP_EXPIRY = timedelta(hours=2)
# A step makes the OCR and up to three AI calls: the reading check, the second reading, and the split.
assert STEP_EXPIRY > 3 * CALL_TIME_LIMIT + OCR_TIME_LIMIT
# What str.strip() removes, for the same check in the database.
WHITE_SPACE = "".join(filter(str.isspace, map(chr, range(0x3001))))


# "refused": the pages are read, but the split did not end, because the model refused it, it broke,
# or the server stopped. The learner can try only the split again.
State = Literal[
    "reading", "failed", "refused", "too_long", "unreadable", "unreadable_pages", "ready"
]

# What Suro does now with a material that it reads. The whole reading is one step.
Activity = Literal["checking_pages", "writing_objectives"]

# The reading of more pages can take a few minutes. In the ledger of 2026-12-27, a material
# of up to 6 pages took 25 to 96 seconds, and one of 26 pages took 233 seconds.
MOST_PAGES_OF_A_SHORT_READING = 10
# The OCR takes about 7 to 11 seconds for a photo.
MOST_QUICK_PHOTOS = 5


class UnreadablePage(BaseModel):
    number: int
    reason: text_layer.Reason


class MaterialView(BaseModel):
    id: int
    state: State
    # None when Suro does not read the material now.
    activity: Activity | None
    # The reading can take a few minutes, because Suro reads many pages. False until the pages are
    # saved, because Suro does not know before that which ones it can read.
    is_long: bool
    session_name: str
    objectives: list[ObjectiveView]
    # The pages that Suro could not read. It does not teach or check them.
    unreadable_pages: list[UnreadablePage]
    # Without the pages above, something is left to teach.
    has_readable_pages: bool
    # The pages that only the model read, so code could not check the reading.
    unchecked_pages: list[int]
    # The types of practice question that the learner prefers. Empty: Suro chooses.
    question_types: list[PracticeType]
    # The learner's last request to change the objectives. None before the first one.
    change: ChangeView | None


NO_MATERIAL = "Suro has no material with this number."


def step_expired(material: Material, now: datetime) -> bool:
    return now - material.step_started_at >= STEP_EXPIRY


def state_of(material: Material, now: datetime) -> State:
    """The state for the learner. A reading that a server stop cut off has failed.

    A split that was cut off is "refused", because the reading is paid and saved. The
    learner can then try only the split again.
    """
    if material.status == "splitting":
        return "refused" if step_expired(material, now) else "reading"
    if material.status == "reading" and step_expired(material, now):
        return "failed"
    return cast("State", material.status)


def activity_of(material: Material, now: datetime) -> Activity | None:
    if state_of(material, now) != "reading":
        return None
    return "writing_objectives" if material.status == "splitting" else "checking_pages"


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
    pages = (
        await db.execute(
            select(
                Page.number,
                Page.unreadable_reason,
                Page.read_from,
                func.btrim(Page.text, WHITE_SPACE) == "",
            )
            .where(Page.material_id == material_id)
            .order_by(Page.number)
        )
    ).all()
    to_read = [page for page in pages if page.unreadable_reason is None]
    return MaterialView(
        id=material.id,
        state=state_of(material, now),
        activity=activity_of(material, now),
        is_long=len(to_read) > MOST_PAGES_OF_A_SHORT_READING
        # The OCR reads the photos before their pages are saved.
        or (photos.is_set(material.fingerprint) and material.page_count > MOST_QUICK_PHOTOS),
        session_name=material.session_name,
        objectives=objectives,
        unreadable_pages=[
            UnreadablePage(number=number, reason=reason)
            for number, reason, _, _ in pages
            if reason is not None
        ],
        has_readable_pages=any(
            read_from == "picture" or not empty for _, _, read_from, empty in to_read
        ),
        unchecked_pages=[page.number for page in to_read if page.read_from == "picture"],
        question_types=cast("list[PracticeType]", material.question_types),
        change=change_view(material, expired=step_expired(material, now)),
    )


async def material_view(database: Database, clock: Clock, material_id: int) -> MaterialView:
    """The view of the material, in its own transaction."""
    now = clock.now()
    async with database.transaction() as db:
        return await material_view_in(db, now, material_id)
