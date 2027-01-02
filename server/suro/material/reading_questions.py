"""The questions on a reading of a scan or a photo that the OCR does not confirm.

The row of a page stays as the two readers left it, and each answer of the learner is in its own
row here. Code that needs the text or the index of a page gets them from `answered_pages`.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import ForeignKey, String, false, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from suro.material.text_layer import ReadFrom, Reason
from suro.models import Base, Page

Kind = Literal["date", "number", "name", "term"]
Answer = Literal["confirmed", "typed", "skipped"]


class ReadingQuestion(Base):
    """One item of a page that the model read and the OCR did not find, and the learner's answer."""

    __tablename__ = "reading_questions"

    # In the order of the screen.
    id: Mapped[int] = mapped_column(primary_key=True)
    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id"), index=True)
    page: Mapped[int]
    kind: Mapped[Kind] = mapped_column(String)
    read: Mapped[str]
    # None: the learner gave no answer yet.
    answer: Mapped[Answer | None] = mapped_column(String)
    # What the page says, for the answer "typed".
    typed: Mapped[str | None]
    # "Skip all" skipped it, which closes the list for good.
    closed: Mapped[bool] = mapped_column(default=False, server_default=false())

    @property
    def confirmed(self) -> str | None:
        """What the page says by the learner's word. None for an open or a skipped question."""
        return {"confirmed": self.read, "typed": self.typed}.get(self.answer or "")


async def ask_about_readings(db: AsyncSession, material_id: int) -> int | None:
    """Saves the questions of a material whose readings are final, and returns their number.

    None: the OCR read no page of the material.
    """
    pages = (
        await db.scalars(
            select(Page)
            .where(
                Page.material_id == material_id,
                Page.read_from == "ocr",
                Page.unreadable_reason.is_(None),
            )
            .order_by(Page.number)
        )
    ).all()
    if not pages:
        return None
    questions = [
        ReadingQuestion(
            material_id=material_id, page=page.number, kind=_kind(page, read), read=read
        )
        for page in pages
        # A date of the line is also one of its numbers.
        for read in dict.fromkeys(page.not_confirmed)
    ]
    # The sort keeps the order of the pages.
    db.add_all(sorted(questions, key=lambda q: {"name": 1, "term": 2}.get(q.kind, 0)))
    return len(questions)


def _kind(page: Page, read: str) -> Kind:
    if read in page.dates:
        return "date"
    if read in page.names:
        return "name"
    # A number can be only in the line, and in no list.
    return "term" if read in page.terms else "number"


async def questions_of(db: AsyncSession, material_id: int) -> Sequence[ReadingQuestion]:
    """The questions of the material, in the order of the screen."""
    return (
        await db.scalars(
            select(ReadingQuestion)
            .where(ReadingQuestion.material_id == material_id)
            .order_by(ReadingQuestion.id)
        )
    ).all()


@dataclass(frozen=True)
class AnsweredPage:
    """A page with the learner's answers: its text layer, and its line and lists in the index."""

    number: int
    unreadable_reason: Reason | None
    read_from: ReadFrom
    text: str
    line: str | None
    names: list[str]
    terms: list[str]
    dates: list[str]
    numbers: list[str]
    not_confirmed: list[str]


async def answered_pages(
    db: AsyncSession, material_id: int, numbers: list[int] | None = None
) -> list[AnsweredPage]:
    """These pages of the material in order, or all of them, with the learner's answers."""
    query = select(Page).where(Page.material_id == material_id).order_by(Page.number)
    if numbers is not None:
        query = query.where(Page.number.in_(numbers))
    pages = (await db.scalars(query)).all()
    # Most materials have no scan, and need no second query.
    has_scans = any(page.read_from == "ocr" for page in pages)
    questions = await questions_of(db, material_id) if has_scans else []
    return [_answered(page, [q for q in questions if q.page == page.number]) for page in pages]


def _answered(page: Page, questions: list[ReadingQuestion]) -> AnsweredPage:
    said = {q.read: q.confirmed for q in questions if q.confirmed is not None}

    def each(items: list[str]) -> list[str]:
        # Two items can be the same one after an answer.
        return list(dict.fromkeys(said.get(item, item) for item in items)) if said else items

    items = [*page.names, *page.terms, *page.dates, *page.numbers, *page.not_confirmed]
    return AnsweredPage(
        number=page.number,
        unreadable_reason=page.unreadable_reason,
        read_from=page.read_from,
        # After the text, because nobody knows which words of the OCR are the wrong ones.
        text="\n".join([page.text, *said.values()]),
        line=_corrected(page.line, items, said) if page.line and said else page.line,
        names=each(page.names),
        terms=each(page.terms),
        dates=each(page.dates),
        numbers=each(page.numbers),
        not_confirmed=[item for item in page.not_confirmed if item not in said],
    )


def _corrected(line: str, items: list[str], said: dict[str, str]) -> str:
    """The line with what the page says in place of each item that the learner answered.

    It is one pass over every item of the page, the longest first. So no correction changes
    another one, or another item, such as "Juan Luna" when only "Luna" is corrected.
    """
    # An item can start a sentence.
    forms = {_capital(read): _capital(word) for read, word in said.items()}
    forms |= {item: item for item in items if item} | said
    pattern = "|".join(
        _EDGES[form[0].isdigit()][0] * form[0].isalnum()
        + re.escape(form)
        + _EDGES[form[-1].isdigit()][1] * form[-1].isalnum()
        for form in sorted(forms, key=len, reverse=True)
    )
    return re.sub(pattern, lambda found: forms[found[0]], line)


# What cannot stand before and after an item in the line. A letter can stand beside a number, as in
# 25kg, but no number stands inside a longer one, as 5 in 1.5. An accent can be its own character.
_EDGES = {
    True: (r"(?<!\d)(?<!\d[.,])", r"(?!\d)(?![.,]\d)"),
    False: (r"(?<!\w)", r"(?![\w\u0300-\u036f])"),
}


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]
