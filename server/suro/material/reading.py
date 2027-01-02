"""The reading check: one AI call writes the page layer of the index, and code checks it."""

import asyncio
import base64
import json
import logging
import re
import unicodedata
from dataclasses import dataclass, field

from pydantic import BaseModel
from sqlalchemy import update

from suro.database import Database
from suro.ledger import ask
from suro.material import intake, text_layer
from suro.material.text_layer import PageText
from suro.models import AfterRefusal, Page
from suro.outside import AiRequest, OutsideServices
from suro.replies import Text, parsed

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
# For a scan, a photo, or a page that the learner wants to use as a picture.
SCANS = (
    " Some pages are scans, photos, or pictures: {pages}. On them, the writing in the image is the"
    " text of the page. Never guess at a word that you cannot read: leave it out."
)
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
        job: str, document: dict, task: str, numbers: list[int], after_refusal: AfterRefusal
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
                            + (intake.TEXT_PAGES if pasted_text else "")
                            + scans_among(numbers, pages)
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
            database,
            outside,
            request,
            learner_id=learner_id,
            material_id=material_id,
            after_refusal=after_refusal,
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
        "reading_failed",
    )
    checked = await asyncio.to_thread(check_pages, first, pages, seen)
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
            "went_on",
        )
        rechecked = await asyncio.to_thread(check_pages, second, pages, again)
        for n in again:
            # A second line replaces a missing first one, or one with as many items not found.
            new, old = rechecked[n], checked[n]
            if new.reading is not None and (
                old.reading is None or len(new.not_found) <= len(old.not_found)
            ):
                checked[n] = new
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


def scans_among(numbers: list[int], pages: list[PageText]) -> str:
    """The sentence on the scans of a file that holds these pages of the material, if any."""
    scans = [
        i
        for i, n in enumerate(numbers, 1)
        if pages[n - 1].read_from != "text" and pages[n - 1].unreadable_reason is None
    ]
    return SCANS.format(pages=", ".join(f"page {i}" for i in scans)) if scans else ""


def check_pages(
    readings: dict[int, PageReading], pages: list[PageText], numbers: list[int]
) -> dict[int, Checked]:
    """Checks the reading of each of these pages. It is slow work for the processor."""
    return {n: check(readings.get(n), pages[n - 1]) for n in numbers}


def disagrees(checked: Checked, page: PageText) -> bool:
    return bool(checked.not_found) or (checked.reading is None and page.readable)


async def save(database: Database, material_id: int, checked: dict[int, Checked]) -> None:
    rows = [
        {
            "material_id": material_id,
            "number": number,
            **c.reading.model_dump(exclude={"page"}),
            "not_confirmed": c.not_found,
        }
        for number, c in checked.items()
        if c.reading is not None
    ]
    if rows:
        async with database.transaction() as db:
            # An update by the primary key of each row.
            await db.execute(update(Page), rows)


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
    if page.read_from == "picture":
        return Checked(reading)
    text = _alike(page.text)
    # A hyphen at a line break can join the parts of one word, or two words.
    texts = list(dict.fromkeys(_spaced(_BREAK_AFTER_HYPHEN.sub(j, text)) for j in ("", "-")))
    numbers = [*reading.numbers, *_numbers_missing(reading.line, page.text, texts)]
    not_found = [
        item
        for item in [*reading.names, *reading.terms]
        if not any(_has_words(t, item, plural=item in reading.terms) for t in texts)
    ] + [
        item
        for item, date in [*((d, True) for d in reading.dates), *((n, False) for n in numbers)]
        if not any(_has_number(t, item, date=date) for t in texts)
    ]
    if page.read_from == "ocr":
        not_found = [item for item in not_found if not any(_has_each_word(t, item) for t in texts)]
    item_count = len(reading.names) + len(reading.terms) + len(reading.dates) + len(numbers)
    return Checked(reading, not_found, item_count)


def _numbers_missing(line: str, page: str, texts: list[str]) -> list[str]:
    """Each number of the line that the page does not write in the same way.

    Made alike, the ½ of 12½ and the ⁶ of 10⁶ become digits. So the number counts without them, and
    with the exponent only where the page has it as a plain digit: 106 for 10⁶.
    """
    written = set(_NUMBER.findall(page))
    return [
        number
        for number, raised in re.findall(rf"({_NUMBER.pattern})([⁰¹²³⁴-⁹]*)", line)
        if number not in written
        and not (raised and any(_has_number(t, number + raised, date=False) for t in texts))
    ]


def _has_each_word(text: str, item: str) -> bool:
    """Whether the text has each word of an item of several words, and the important ones close by.

    The OCR can misread a word between a number and its unit, and a page can join two terms. The
    numbers of an item must stand in their order with one of its words, or all its words if it has
    no number. A single letter counts for nothing: almost every page has the "a" of "Vitamin A".
    """
    words = [word.strip(",.;:") for word in item.split()]
    if len(words) < 2 or any(len(word) < 2 and not word.isdigit() for word in words):
        return False
    patterns = {
        word: _number(word, date=False) if any(c.isdigit() for c in word) else _word(word)
        for word in words
    }
    if not all(re.search(pattern, text) for pattern in patterns.values()):
        return False
    plain = [word for word in words if not any(c.isdigit() for c in word)]
    numbered = len(plain) < len(words)
    together = [[w for w in words if w not in plain or w == one] for one in plain]
    return any(
        re.search(_NEAR.join(patterns[word] for word in group), text)
        for group in (together if numbered and plain else [words])
    )


# Between two words of an item. Another number there belongs to something else, and 600 million is
# not 600 thousand.
_NEAR = r"(?:(?!\b(?:thousand|million|billion|trillion|libo|milyon|bilyon)\b)\D){0,30}?"


def _has_words(text: str, item: str, *, plural: bool) -> bool:
    """Whether the text has the item as whole words. A term also matches its plural."""
    item = "".join(_alike(item).split())
    forms = [item]
    if plural:
        forms += [item + "s", item + "es", *([item[:-1] + "ies"] if item.endswith("y") else [])]
    return any(re.search(_word(form), text) for form in forms)


def _word(item: str) -> str:
    """The pattern of the item as whole words.

    A PDF can put a stray space inside a word, so a space can come between any two characters.
    """
    item = "".join(_alike(item).split())
    return (
        (r"(?<![^\W_])" if item[:1].isalnum() else "")
        + " ?".join(map(re.escape, item))
        + (r"(?![^\W_])" if item[-1:].isalnum() else "")
    )


def _has_number(text: str, item: str, *, date: bool) -> bool:
    """Whether the text has the date or the number, and not only inside a longer number."""
    return re.search(_number(item, date=date), text) is not None


def _number(item: str, *, date: bool) -> str:
    """The pattern of the date or the number.

    A space can come between a digit and another character, but never between two digits. A
    date can stand inside a dotted date, such as 1898 in 12.03.1898.
    """
    item = _spaced(_alike(item))
    pattern = ""
    for before, character in zip(" " + item, item, strict=False):
        if character == " ":
            continue
        if before == " " or not (before.isdigit() and character.isdigit()):
            pattern += " ?"
        pattern += re.escape(character)
    pattern = pattern.removeprefix(" ?")
    if date:
        return rf"(?<!\d){pattern}(?!\d)"
    return rf"(?<!\d)(?<!\d[.,]){pattern}(?![.,]?\d)"
