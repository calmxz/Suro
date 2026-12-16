"""The reading check: one AI call writes the page layer of the index, and code checks it."""

import base64
import json
import logging
import re
import unicodedata
from dataclasses import dataclass, field

from pydantic import BaseModel
from sqlalchemy import update

from suro import intake, split, text_layer
from suro.database import Database
from suro.ledger import ask
from suro.models import Page
from suro.outside import AiRequest, OutsideServices
from suro.replies import Text, parsed
from suro.text_layer import PageText

log = logging.getLogger(__name__)

MODEL = "claude-sonnet-5-5"
EFFORT = "low"
# Thinking counts toward the limit, so it leaves room for the thinking and the whole JSON.
MAX_TOKENS = 64000

SYSTEM = (
    "You work on a study material for a tutoring system for adult learners. "
    "The instructions follow the material."
)

INSTRUCTIONS = """Read the attached material, and write an entry for each page. Page 1 is the first page of the file, whatever number is printed on it.

For each page, fill these fields.
- line: one sentence on what the page says, in the language of the page. The line can say what a picture on the page shows. Write a number in the line only if the text of the page writes it.
- names: the names of people, places, organizations, and works.
- terms: the terms that the page teaches or uses as special words.
- dates: the dates and years.
- numbers: the other numbers.

Take the names, terms, dates, and numbers only from the text of the page, and not from a picture. Copy each one exactly as the text of the page writes it. Every name, term, date, and number in the line must also be in its list when the text of the page has it.

For an empty page, write an empty line and empty lists."""

TASK = "Read this material."
AGAIN = (
    "Code did not find some items of an earlier reading in the text of these pages. "
    "Read the pages again, and write each entry again. The items that code did not find:"
)

_LIST = {"type": "array", "items": {"type": "string"}}
SCHEMA = {
    "type": "object",
    "properties": {
        "pages": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "page": {"type": "integer"},
                    "line": {"type": "string"},
                    "names": _LIST,
                    "terms": _LIST,
                    "dates": _LIST,
                    "numbers": _LIST,
                },
                "required": ["page", "line", "names", "terms", "dates", "numbers"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["pages"],
    "additionalProperties": False,
}


class PageReading(BaseModel):
    page: int
    line: Text
    names: list[Text]
    terms: list[Text]
    dates: list[Text]
    numbers: list[Text]


class Reading(BaseModel):
    pages: list[PageReading]


@dataclass
class Checked:
    """A page's reading after the check by code. A page with no reading has no line."""

    reading: PageReading | None
    not_found: list[str] = field(default_factory=list)
    item_count: int = 0


async def check_reading(
    database: Database,
    outside: OutsideServices,
    *,
    learner_id: int,
    material_id: int,
    file_id: str,
    data: bytes,
    pages: list[PageText],
    pasted_text: bool,
) -> None:
    """Writes the page layer of the index, and saves it. It raises UnusableReply.

    Only the first reading can fail the material. A failed second reading keeps the first.
    """

    async def read(
        job: str, document: dict, task: str, numbers: list[int]
    ) -> dict[int, PageReading]:
        """The reading of each page, by its number in the material."""
        request = AiRequest(
            job=job,
            model=MODEL,
            effort=EFFORT,
            system=SYSTEM,
            messages=[
                {
                    "role": "user",
                    "content": [
                        document,
                        {
                            "type": "text",
                            "text": INSTRUCTIONS
                            + (split.TEXT_PAGES if pasted_text else "")
                            + "\n\n"
                            + task,
                        },
                    ],
                }
            ],
            output_schema=SCHEMA,
            max_tokens=MAX_TOKENS,
        )
        reply = await ask(
            database, outside, request, learner_id=learner_id, material_id=material_id
        )
        result = parsed(reply, job, Reading)
        readings: dict[int, PageReading] = {}
        for page in result.pages:
            # From the numbers of the file that the model read to the numbers of the material.
            if 1 <= page.page <= len(numbers):
                readings.setdefault(numbers[page.page - 1], page)
        return readings

    # The pages that the model sees. It sees a blank page in place of each other one.
    seen = [n for n, page in enumerate(pages, 1) if page.unreadable_reason is None]
    first = await read(
        "reading_check",
        {"type": "document", "source": {"type": "file", "file_id": file_id}},
        TASK,
        list(range(1, len(pages) + 1)),
    )
    checked = {n: check(first.get(n), pages[n - 1]) for n in seen}
    await save(database, material_id, checked)

    again = [n for n in seen if disagrees(checked[n], pages[n - 1])]
    if not again:
        return
    for n in again:
        c = checked[n]
        log.warning(
            "The reading of page %d of the material %d disagrees with its text: %s.",
            n,
            material_id,
            "no line"
            if c.reading is None
            else f"{len(c.not_found)} of {c.item_count} items not found",
        )
    not_found = "\n".join(
        f"Page {i}: "
        + (
            "no entry"
            if checked[n].reading is None
            else ", ".join(json.dumps(item, ensure_ascii=False) for item in checked[n].not_found)
        )
        for i, n in enumerate(again, 1)
    )
    try:
        if pasted_text:
            marked = intake.marked_pages([pages[n - 1].text for n in again])
            source = {"type": "text", "media_type": "text/plain", "data": marked}
        else:
            cut = base64.b64encode(await text_layer.cut_pdf(data, again)).decode()
            source = {"type": "base64", "media_type": "application/pdf", "data": cut}
        second = await read(
            "reading_check_again",
            {"type": "document", "source": source},
            f"{AGAIN}\n{not_found}",
            again,
        )
        for n in again:
            # A missing second line never replaces a first one.
            if (c := check(second.get(n), pages[n - 1])).reading is not None:
                checked[n] = c
            log.warning(
                "After the second reading, page %d of the material %d has %d items not confirmed.",
                n,
                material_id,
                len(checked[n].not_found),
            )
        await save(database, material_id, {n: checked[n] for n in again})
    except Exception:
        # The first lines are saved, so the material goes on to the split.
        log.exception("The second reading of the material %d failed.", material_id)


def disagrees(checked: Checked, page: PageText) -> bool:
    return bool(checked.not_found) or (checked.reading is None and page.readable)


async def save(database: Database, material_id: int, checked: dict[int, Checked]) -> None:
    async with database.transaction() as db:
        for number, c in checked.items():
            reading = c.reading
            if reading is None:
                continue
            await db.execute(
                update(Page)
                .where(Page.material_id == material_id, Page.number == number)
                .values(
                    line=reading.line,
                    names=reading.names,
                    terms=reading.terms,
                    dates=reading.dates,
                    numbers=reading.numbers,
                    not_confirmed=c.not_found,
                )
            )


# The code check. A false disagreement costs a paid call, so both sides are made alike.
_ALIKE = str.maketrans(
    {
        **dict.fromkeys("\u2018\u2019\u201a\u201b\u2032", "'"),
        **dict.fromkeys("\u201c\u201d\u201e\u201f\u2033", '"'),
        **dict.fromkeys("\u2010\u2011\u2012\u2013\u2014\u2015\u2212", "-"),
        "\u00ad": None,
    }
)
_BREAK_AFTER_HYPHEN = re.compile(r"-[^\S\n]*\n\s*")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def _alike(text: str) -> str:
    return unicodedata.normalize("NFKC", text).casefold().translate(_ALIKE)


def _spaced(text: str) -> str:
    return " ".join(text.split())


def check(reading: PageReading | None, page: PageText) -> Checked:
    """The reading, with each of its items that the text of the page does not have.

    An empty line for a page with text counts as no reading.
    """
    if reading is None or (reading.line.strip() == "" and page.readable):
        return Checked(None)
    text = _alike(page.text)
    # A hyphen at a line break can join the parts of one word, or two words.
    texts = [_spaced(_BREAK_AFTER_HYPHEN.sub(joint, text)) for joint in ("", "-")]
    words = [_word_edges(t) for t in texts]
    numbers = [*reading.dates, *reading.numbers, *_NUMBER.findall(_alike(reading.line))]
    not_found = [
        item
        for item in [*reading.names, *reading.terms]
        if not any(_has_words(w, item, plural=item in reading.terms) for w in words)
    ] + [item for item in numbers if not any(_has_number(t, item) for t in texts)]
    return Checked(reading, not_found, len(reading.names) + len(reading.terms) + len(numbers))


def _word_edges(text: str) -> tuple[str, set[int]]:
    """The text without spaces, and each place in it where a word can start or end.

    A PDF can put a stray space inside a word, so each space is such a place.
    """
    spaceless = text.replace(" ", "")
    edges = {0, len(spaceless)}
    position = 0
    for part in text.split(" ")[:-1]:
        position += len(part)
        edges.add(position)
    edges.update(
        i
        for i in range(1, len(spaceless))
        if not (spaceless[i - 1].isalnum() and spaceless[i].isalnum())
    )
    return spaceless, edges


def _has_words(words: tuple[str, set[int]], item: str, *, plural: bool) -> bool:
    """Whether the text has the item as whole words. A term also matches its plural."""
    spaceless, edges = words
    item = "".join(_alike(item).split())
    forms = [item]
    if plural:
        forms += [item + "s", item + "es", *([item[:-1] + "ies"] if item.endswith("y") else [])]
    for form in forms:
        start = spaceless.find(form)
        while start != -1:
            if start in edges and start + len(form) in edges:
                return True
            start = spaceless.find(form, start + 1)
    return False


def _has_number(text: str, item: str) -> bool:
    """Whether the text has the date or the number, and not only inside a longer number."""
    words = _spaced(_alike(item)).split(" ")
    pattern = r"(?<!\d)(?<!\d[.,])" + " ?".join(map(re.escape, words)) + r"(?![.,]?\d)"
    return re.search(pattern, text) is not None
