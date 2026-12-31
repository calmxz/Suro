"""Reads the moments of the tutor's test set from a database, once.

The local file moments.json names each moment: the saved question of a new try, the words of the
learner, and the parts of the answer. The open questions and their verdicts come from the note that
the session saved, because the records of now have later verdicts.
"""

import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Literal

from sqlalchemy import exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from set_runs import write_whole
from suro.assessment.assessment_models import AssessmentQuestion
from suro.database import Database
from suro.gap.gap_models import TryQuestion
from suro.material.intake import marked_pages
from suro.models import (
    Concept,
    Material,
    Page,
    QuizAnswer,
    QuizQuestion,
    TutorConversation,
    TutorTurn,
)
from suro.tutor import tutor
from suro.tutor.tutor_opening import reading_of
from suro.tutor.tutor_queries import objectives_of
from tutor_set.moments import EXPORTED, Handoff, Moment, OpenQuestion

NAMED = "moments.json"
_JSON = r'("(?:[^"\\]|\\.)*")'
VERDICT = re.compile(
    rf"^- Question: {_JSON}\. Latest verdict: (probe|reteach)\. The judge's reason: {_JSON}$",
    re.MULTILINE,
)
HANDED_OFF = re.compile(
    r"The learner comes back after a pause\.[^\n]*\n\n(?P<place>.+?)\n\n"
    r"What the quiz answers[^\n]*\n(?P<records>.+?)\n\n"
    r"The last messages[^\n]*\n(?P<messages>.+?)\n\nGo on from there\.[^\n]*",
    re.DOTALL,
)
QUOTES = "\n\nBelow are the learner's latest texts"
THINKING = ("thinking", "redacted_thinking")


async def export(database: Database, folder: Path) -> None:
    named = json.loads((folder / NAMED).read_text(encoding="utf-8"))
    async with database.transaction() as db:
        moments = [await moment_of(db, one) for one in named]
    text = json.dumps([m.model_dump() for m in moments], ensure_ascii=False, indent=1)
    write_whole(folder / EXPORTED, text + "\n")
    print(f"{len(moments)} moments are in {folder / EXPORTED}.")


async def moment_of(db: AsyncSession, named: dict[str, Any]) -> Moment:
    """The moment of one entry: just before the question of its try, or just after it.

    A new try starts from the note that asked for the question. A side question comes after it.
    """
    tried = await db.get_one(TryQuestion, named["try"])
    talk = await db.get_one(TutorConversation, tried.conversation_id)
    concept = await db.get_one(Concept, tried.concept_id)
    material = await db.get_one(Material, talk.material_id)
    if material.kind != "text":
        sys.exit(f"{named['id']}: the material is a file, and the set sends only pasted text.")
    turns = (
        await db.scalars(
            select(TutorTurn)
            .where(TutorTurn.conversation_id == talk.id)
            .order_by(TutorTurn.position)
        )
    ).all()
    replied = next(
        i
        for i, turn in enumerate(turns)
        if turn.role == "assistant" and (turn.shown or "").endswith(tried.question)
    )
    asked = turns[replied - 1]
    new_try = named["kind"] == "new_try"
    history = turns[: replied - 1 if new_try else replied + 1]
    # A pause brings a new first message, so the history starts at the last one before the moment.
    start = max(i for i, turn in enumerate(history) if opens(turn))
    objectives = await objectives_of(db, material.id)
    taught = next(e for e in objectives if e.objective.id == talk.objective_id)
    reading = await reading_of(db, material, objectives, taught)
    pages = await db.scalars(
        select(Page.text)
        .where(Page.material_id == material.id, Page.number.in_(reading.numbers))
        .order_by(Page.number)
    )
    instructions = json.loads(history[start].content)[2]["text"]
    # What follows the fields: what to do first, or the handoff after a pause. Then the quotes.
    fields = instructions.index("The fields of your reply")
    ending, _, quotes = instructions[instructions.index("\n\n", fields) + 2 :].partition(QUOTES)
    if (opening := opening_of(ending)) is None:
        sys.exit(f"{named['id']}: the first message ends in a way that the export does not know.")
    moment = Moment(
        id=named["id"],
        kind=named["kind"],
        concept=concept.name,
        parts=named["parts"],
        pages=marked_pages(list(pages)),
        pages_text=reading.pages_text,
        index=reading.index,
        objective=taught.objective.title,
        concepts=[c.name for c in taught.concepts],
        opening=opening,
        wrote_first=[json.loads(line) for line in quotes.splitlines() if line.startswith("{")],
        turns=[message(turn) for turn in history[start + 1 :]],
        said=named["said"],
        wrote=[],
    )
    if new_try:
        moment.language = named["language"]
        moment.try_number = tried.try_number
        moment.by_assessment = tried.assessment_question_id is not None
        moment.open_questions = open_questions(json.loads(asked.content)[-1]["text"])
        moment.earlier = await earlier_questions(db, concept.id, asked.created_at)
        if not moment.open_questions:
            sys.exit(f"{named['id']}: the saved note has no open question.")
        # A new first message has the quotes already: see read_history.
        if start < len(history) - 1:
            moment.wrote = await wrote(db, talk, asked.created_at)
    else:
        moment.question = tried.question
        moment.criterion = tried.mastery_criterion
        moment.good_reply = named.get("good_reply", "")
        after = turns[replied].created_at + timedelta(microseconds=1)
        moment.wrote = await wrote(db, talk, after)
    return moment


def opening_of(ending: str) -> Literal["start", "known"] | Handoff | None:
    """What a saved first message ends with. A session can have older words of the same ending."""
    if ending.startswith("Start now: "):
        return "start"
    if ending.startswith("The learner says that they know "):
        return "known"
    found = HANDED_OFF.fullmatch(ending)
    return Handoff(**found.groupdict()) if found else None


def opens(turn: TutorTurn) -> bool:
    return json.loads(turn.content)[0]["type"] == "document"


def message(turn: TutorTurn) -> dict[str, Any]:
    """A saved message without its thinking, which another model can refuse."""
    content = tutor.echoed(json.loads(turn.content))
    return {"role": turn.role, "content": [b for b in content if b["type"] not in THINKING]}


def open_questions(note: str) -> list[OpenQuestion]:
    return [
        OpenQuestion(asked=json.loads(asked), verdict=verdict, reason=json.loads(reason))
        for asked, verdict, reason in VERDICT.findall(note)
    ]


async def earlier_questions(db: AsyncSession, concept_id: int, before: datetime) -> list[str]:
    """The questions on the concept that the learner had at that time: see gap_rules."""
    answered = exists().where(
        QuizAnswer.quiz_question_id == QuizQuestion.id, QuizAnswer.created_at < before
    )
    queries = (
        select(QuizQuestion.question)
        .where(QuizQuestion.concept_id == concept_id, answered)
        .order_by(QuizQuestion.position),
        select(AssessmentQuestion.question)
        .where(AssessmentQuestion.concept_id == concept_id, AssessmentQuestion.asked_at < before)
        .order_by(AssessmentQuestion.id),
        select(TryQuestion.question)
        .where(TryQuestion.concept_id == concept_id, TryQuestion.created_at < before)
        .order_by(TryQuestion.id),
    )
    return [text for query in queries for text in await db.scalars(query)]


async def wrote(db: AsyncSession, talk: TutorConversation, before: datetime) -> list[dict]:
    """The quotes for the learner's language at that time: see language_quotes.

    There are none when no other objective of the material had started.
    """
    of_material = (
        select(TutorTurn.shown, TutorTurn.shown_as)
        .join(TutorConversation, TutorConversation.id == TutorTurn.conversation_id)
        .where(TutorConversation.material_id == talk.material_id, TutorTurn.created_at < before)
    )
    other = of_material.where(TutorConversation.id != talk.id).limit(1)
    if (await db.execute(other)).first() is None:
        return []
    newest_first = of_material.where(
        TutorTurn.shown.is_not(None),
        or_(TutorTurn.shown_as.is_(None), TutorTurn.shown_as == "quiz_answer"),
    ).order_by(
        TutorTurn.created_at.desc(), TutorTurn.conversation_id.desc(), TutorTurn.position.desc()
    )
    learner = await db.execute(
        newest_first.where(TutorTurn.role == "user").limit(tutor.SAMPLE_MESSAGES)
    )
    messages = [
        {shown_as or "learner_message": text[: tutor.SAMPLE_LENGTH]}
        for text, shown_as in learner
        if text is not None
    ]
    if not messages:
        return []
    messages.reverse()
    reply = await db.scalar(newest_first.where(TutorTurn.role == "assistant").limit(1))
    return messages + ([{"tutor_message": reply[: tutor.SAMPLE_LENGTH]}] if reply else [])
