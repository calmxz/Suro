"""The questions on a reading of a scan or a photo that the OCR does not confirm.

The row of a page stays as the two readers left it, and each answer of the learner is in its own
row here. Code that needs the text or the index of a page gets them from `answered_pages`.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import ForeignKey, String, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, defer, mapped_column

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

    @property
    def page_says(self) -> str | None:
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


async def answered_pages(
    db: AsyncSession, material_id: int, numbers: list[int] | None = None
) -> list[AnsweredPage]:
    """These pages of the material in order, or all of them, with the learner's answers."""
    query = (
        select(Page)
        .options(defer(Page.boxes))
        .where(Page.material_id == material_id)
        .order_by(Page.number)
    )
    if numbers is not None:
        query = query.where(Page.number.in_(numbers))
    pages = (await db.scalars(query)).all()
    # Most materials have no scan, and need no second query.
    has_scans = any(page.read_from == "ocr" for page in pages)
    questions = await questions_of(db, material_id) if has_scans else []
    return [_answered(page, [q for q in questions if q.page == page.number]) for page in pages]


def _answered(page: Page, questions: list[ReadingQuestion]) -> AnsweredPage:
    said = {q.read: q.page_says for q in questions if q.page_says is not None}
    settled = said | _inside_longer_items(page, said)

    def each(items: list[str]) -> list[str]:
        # Two items can be the same one after an answer.
        return list(dict.fromkeys(settled.get(item, item) for item in items)) if said else items

    items = [*page.names, *page.terms, *page.dates, *page.numbers, *page.not_confirmed]
    return AnsweredPage(
        number=page.number,
        unreadable_reason=page.unreadable_reason,
        read_from=page.read_from,
        # After the text, because nobody knows which words of the OCR are the wrong ones.
        text="\n".join([page.text, *_missing_in(page.text, said.values())]),
        line=(
            _corrected(page.line, items, _with_plurals(settled, page.terms))
            if page.line and said
            else page.line
        ),
        names=each(page.names),
        terms=each(page.terms),
        dates=each(page.dates),
        numbers=each(page.numbers),
    )


def _inside_longer_items(page: Page, said: dict[str, str]) -> dict[str, str]:
    """Each longer item with no answer, with the corrected number in it, as 1341 in "March 1341".

    The number must be a question only because of that item. The 25 of "25 people" is in a list of
    its own, so it says nothing about "25 March".
    """
    listed = {*page.names, *page.terms, *page.dates, *page.numbers}
    numbers = {r: word for r, word in said.items() if r[0].isdigit() and r not in listed}
    open_items = [item for item in page.not_confirmed if item not in said]
    return {item: _corrected(item, [], numbers) for item in open_items} if numbers else {}


def _with_plurals(settled: dict[str, str], terms: list[str]) -> dict[str, str]:
    """The corrections, also for the plural of a term, which the line can write."""
    return {_plural(t): _plural(settled[t]) for t in terms if t in settled} | settled


def _plural(term: str) -> str:
    if re.search(r"(?:[sxz]|[cs]h)$", term):
        return term + "es"
    return term[:-1] + "ies" if re.search(r"[^aeiou]y$", term) else term + "s"


def _corrected(line: str, items: list[str], said: dict[str, str]) -> str:
    """The line with what the page says in place of each item that the learner answered.

    It is one pass over every item of the page, the longest first. So no correction changes
    another one, or another item, such as "Juan Luna" when only "Luna" is corrected.
    """
    forms = {item: item for item in items if item} | said
    # An item can start a sentence.
    for read, word in list(forms.items()):
        forms.setdefault(_capital(read), _capital(word))
    pattern = "|".join(map(_whole, sorted(forms, key=len, reverse=True)))
    return re.sub(pattern, lambda found: forms[found[0]], line)


def _missing_in(text: str, words: Iterable[str]) -> list[str]:
    """Each of these words that the text does not have, once."""
    return [
        word
        for word in dict.fromkeys(words)
        if not re.search(_whole(word), text, flags=re.IGNORECASE)
    ]


# What can stand before a number with no space. After any other letter, as in CO2, COVID-2, and the
# label P1 of a graph, the number is part of a name. P50 is an amount.
_BEFORE_A_NUMBER = (
    r"(?i:(?<=\bphp)|(?<=\busd)|(?<=\bmid-)|(?<=\bpre-)|(?<=\bpost-)|(?<=\bika-)"
    r"|(?<=\blate-)|(?<=\bearly-))"
    r"|(?<=\bP)(?=\d\d|\d,\d)"
)
# What cannot stand before and after a number, and a word. A unit can follow a number, as in 25kg.
# The 5 in 1.5 is part of a number. An accent can be a character of its own.
_EDGES = {
    True: (
        rf"(?<!\d)(?<!\d[.,])(?:(?<![^\W\d_])(?<![^\W\d_]-)|{_BEFORE_A_NUMBER})",
        r"(?!\d)(?![.,]\d)",
    ),
    False: (r"(?<!\w)", r"(?![\w\u0300-\u036f])"),
}


def _whole(item: str) -> str:
    """The pattern of an item that is not a part of a longer word or number."""
    before = _EDGES[item[0].isdigit()][0] if item[0].isalnum() else ""
    after = _EDGES[item[-1].isdigit()][1] if item[-1].isalnum() else ""
    return before + re.escape(item) + after


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]
