"""The learner answers the questions on a reading that Suro is not sure of.

They can do it at the review and at any time after it, also during a quiz and while Suro writes a
reply. An objective that started keeps the index of its saved first message: see ADR 0037.
"""

import asyncio
import re
from difflib import SequenceMatcher
from typing import Any

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import select, update

from suro.database import Database
from suro.material.material_view import MaterialView, material_view
from suro.material.materials import Problem
from suro.material.page_images import page_images, part_of
from suro.material.reading_questions import Answer, ReadingQuestion
from suro.models import Learner, Material, Page
from suro.outside import Box, OutsideServices
from suro.replies import Text
from suro.sessions.session_name import one_line
from suro.teaching.teaching import ready_material

NO_QUESTION = "Suro has no such question on a reading."
NOTHING_TYPED = "Type what the page says first."
TYPED_LIMIT = 200
TOO_LONG_TYPED = f"This is longer than {TYPED_LIMIT} characters. Type only what the page says here."
OTHER_ANSWER = (
    "Suro has another answer on “{read}” already. Check it, and change it if it is wrong."
)
# Below this likeness, no line of the OCR is about the item, and a part of the page would mislead. One
# wrong letter of four gives 0.75, and "Milan" gets 0.6 from "killed many".
ALIKE = 0.7

# A whole number, with its decimals and its thousands. Two numbers can be a point of a graph, as in
# (2600,80).
_NUMBER = re.compile(r"\d+(?:\.\d+|,\d{3}(?!\d))*")


class SeenAnswer(BaseModel):
    """The answer that the learner saw when they gave a new one. None: the question was open."""

    answer: Answer | None
    typed: Text | None


class ReadingAnswer(BaseModel):
    answer: Answer
    # What the page says, for the answer "typed".
    typed: Text | None = None
    # A late request must not replace a newer answer. None: a screen from before this field.
    seen: SeenAnswer | None = None


def closest_box(read: str, text: str, boxes: list[Box]) -> Box | None:
    """The place of the line of the OCR that is most like the item. None: no place is known."""
    lines = text.split("\n")
    if len(lines) != len(boxes):
        return None
    matcher = SequenceMatcher(b=read.casefold(), autojunk=False)

    def likeness(line: str) -> float:
        """Of the most similar part of the line. The OCR can leave out the spaces of a line."""
        line = line.casefold()
        # No part starts or ends inside a number: the 80 in 1800 and the 3 in 3.1 are not 80 and 3.
        inside = {i for n in _NUMBER.finditer(line) for i in range(n.start() + 1, n.end())}
        best = 0.0
        for start in range(max(1, len(line) - len(read) + 1)):
            if start in inside or start + len(read) in inside:
                continue
            matcher.set_seq1(line[start : start + len(read)])
            # The quick one is never lower, and most parts end here.
            if matcher.quick_ratio() > max(best, ALIKE - 0.01):
                best = max(best, matcher.ratio())
        return best

    best, box = max(
        ((likeness(line), box) for line, box in zip(lines, boxes, strict=True)),
        key=lambda found: found[0],
    )
    return box if best >= ALIKE else None


def add_reading_routes(app: FastAPI, database: Database, outside: OutsideServices) -> None:
    refusals: dict[int | str, dict[str, Any]] = {
        status: {"model": Problem} for status in (400, 404, 409)
    }

    # Before the next route, which would take "skip-all" for the ID of a question.
    @app.post(
        "/api/materials/{material_id}/readings/skip-all",
        operation_id="skipReadings",
        responses={status: refusals[status] for status in (404, 409)},
    )
    async def skip_readings(material_id: int) -> MaterialView:
        """Skips each question that has no answer, and closes the list."""
        async with database.transaction() as db:
            _, material = await ready_material(db, material_id)
            material.readings_closed = True
            await db.execute(
                update(ReadingQuestion)
                .where(ReadingQuestion.material_id == material_id, ReadingQuestion.answer.is_(None))
                .values(answer="skipped")
            )
        return await material_view(database, outside.clock, material_id)

    @app.post(
        "/api/materials/{material_id}/readings/{reading_id}",
        operation_id="answerReading",
        responses=refusals,
    )
    async def answer_reading(
        material_id: int, reading_id: int, body: ReadingAnswer
    ) -> MaterialView:
        """The learner confirms the reading, types what the page says, or skips.

        The last answer counts. An answer that comes after a newer one is refused.
        """
        typed = None
        if body.answer == "typed":
            typed = one_line(body.typed or "")
            if not typed:
                raise HTTPException(400, NOTHING_TYPED)
            if len(typed) > TYPED_LIMIT:
                raise HTTPException(400, TOO_LONG_TYPED)
        async with database.transaction() as db:
            await ready_material(db, material_id)
            question = await db.get(ReadingQuestion, reading_id)
            if question is None or question.material_id != material_id:
                raise HTTPException(404, NO_QUESTION)
            now = (question.answer, question.typed)
            # The same answer again is no conflict: the reply to the first one got lost.
            if body.seen is not None and now != (body.answer, typed):
                seen_text = None if body.seen.typed is None else one_line(body.seen.typed)
                if now != (body.seen.answer, seen_text):
                    raise HTTPException(409, OTHER_ANSWER.format(read=question.read))
            question.answer, question.typed = body.answer, typed
        return await material_view(database, outside.clock, material_id)

    @app.get(
        "/api/materials/{material_id}/readings/{reading_id}/picture",
        operation_id="readingPicture",
        response_class=Response,
        responses={200: {"content": {"image/jpeg": {}}}, 404: refusals[404]},
    )
    async def reading_picture(
        material_id: int, reading_id: int, *, whole: bool = False
    ) -> Response:
        """The part of the page around a line of the OCR that is like the item, or the whole page."""
        async with database.transaction() as db:
            found = (
                await db.execute(
                    select(ReadingQuestion.read, Page.number, Page.text, Page.boxes, Material)
                    .join(Material, Material.id == ReadingQuestion.material_id)
                    .join(Learner, Learner.id == Material.learner_id)
                    .join(
                        Page,
                        (Page.material_id == Material.id) & (Page.number == ReadingQuestion.page),
                    )
                    .where(
                        ReadingQuestion.id == reading_id,
                        Material.id == material_id,
                        Learner.spends_owner_budget,
                    )
                )
            ).one_or_none()
        if found is None or found.Material.copy_path is None:
            raise HTTPException(404, NO_QUESTION)
        data = await outside.storage.load(found.Material.copy_path)
        [image] = await page_images(data, [found.number])
        box = None
        if not whole:
            box = await asyncio.to_thread(closest_box, found.read, found.text, found.boxes)
        if box is not None:
            image = await asyncio.to_thread(part_of, image, box)
        return Response(image, media_type="image/jpeg")
