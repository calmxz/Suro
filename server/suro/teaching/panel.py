"""The concept panel: each objective with its concepts, their states, and what the learner reads.

The view of the teaching says what a quiz still hides, and what the learner can do now.
"""

from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import Nullable, Row, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from suro.assessment.assessment_rules import Assessment, Slot
from suro.gap.gap_models import TryQuestion
from suro.gap.gap_rules import NOT_MOVE_ON
from suro.judge.judge import PLAIN_HINT, hidden_words, holds_hidden_word, own_words
from suro.judge.judging import passage_of
from suro.models import Concept, MasteryRecord, Objective, QuestionVerdict, QuizAnswer, QuizQuestion

# The web app owns the words: "Explained", "Not yet", "Not asked yet", "Skipped", and "Unavailable".
ConceptState = Literal["explained", "not_yet", "not_asked", "skipped", "unavailable"]


class PanelConcept(BaseModel):
    id: int
    name: str
    state: ConceptState
    # The quiz questions of the concept whose latest verdict is move on. After the final assessment,
    # these fields are about its questions.
    move_ons: int
    question_count: int
    # For not_yet: what the learner reads of the verdict on its first quiz question with a
    # verdict other than move on. The judge's hint, or its reason for an answer with no hint.
    # None while the final assessment or a new check asks about the concept: see ADR 0028.
    reason: str | None
    # For not_yet: the newest answer on the concept is a right one to a new try. The reason, if there
    # is one, is then about an earlier answer to another question. While a new check runs, this is
    # about the answers before it.
    latest_try_right: bool
    # When latest_try_right: the question that is still open, in the words that the learner
    # answered: those of its latest verdict, or of the newest answer when it has no verdict. The
    # reason, if there is one, is about the answer to it. None when Suro never asked it.
    open_question: str | None
    # For explained: the date of its latest verdict.
    verdict_date: datetime | None
    # The answers on these questions with no verdict that Suro does not read now: the judge call
    # broke, was refused, was cut off, or was lost. 0 for an unavailable concept.
    unchecked_answers: int
    # The tries that a verdict counted: 0 for a concept with no verdict. The final assessment counts
    # as the first one again.
    tries: int
    # The final assessment decided the concept. The tries then count from it.
    decided: bool
    # The learner can start to work on the concept now.
    can_work: bool
    # After a refusal, Suro can explain the concept now, or ask a new question on it.
    can_try_again: bool
    # The learner can ask for a new check of the concept now.
    can_check: bool


class PanelObjective(BaseModel):
    title: str
    # The learner removed it at the review, so its concepts are skipped.
    removed: bool
    # The count of the panel, such as 2 of 5: concepts at mastery. An unavailable one never counts.
    explained: int
    concept_count: int
    concepts: list[PanelConcept]


@dataclass(frozen=True)
class LatestVerdict:
    """The latest verdict of a question with its reason and date, if it has one."""

    # The question that the answer with this verdict answered: that one, or the question of a new
    # try. None: Suro never asked one.
    asked: str | None
    verdict: str | None
    reason: str | None
    hint: str | None
    judged_at: datetime | None


def learner_text(hint: str | None, reason: str | None, own: set[str]) -> str | None:
    """The judge's text that the learner reads: the hint, or the reason of an older answer.

    A hidden word passes only as one of the concept's own words.
    """
    text = hint or reason
    if text is None:
        return None
    return PLAIN_HINT if holds_hidden_word(text, own) else text


@dataclass(frozen=True)
class PanelRows:
    """What the panel reads from the database, before a quiz hides a part of it."""

    concepts: Sequence[Row[Objective, int | None, str, bool, str, int]]
    # The latest verdict of each question, by concept, in the order of the questions.
    verdicts: dict[int, list[LatestVerdict]]
    # The own words of each concept whose judge's text holds a hidden word.
    own: dict[int, set[str]]


def _assessed(slot: Slot) -> LatestVerdict:
    """The latest verdict on a question of the final assessment, or on a new try for it."""
    if slot.latest is None:
        last = slot.last
        return LatestVerdict(
            None if last is None else last.question.question, None, None, None, None
        )
    asked, a = slot.latest
    return LatestVerdict(asked, a.verdict, a.reason, a.hint, a.judged_at)


async def panel_rows(
    db: AsyncSession, material_id: int, assessments: Mapping[int, Assessment]
) -> PanelRows:
    concepts = (
        await db.execute(
            select(
                Objective,
                Nullable(Concept.id),
                Concept.name,
                Concept.unavailable,
                MasteryRecord.state,
                MasteryRecord.tries,
            )
            .outerjoin(Concept, Concept.objective_id == Objective.id)
            .outerjoin(MasteryRecord, MasteryRecord.concept_id == Concept.id)
            .where(Objective.material_id == material_id)
            .order_by(Objective.position, Concept.position)
        )
    ).all()
    # A question with no verdict can have a new question in its place, with an answer that Suro could
    # not check.
    tried, its_answer = aliased(TryQuestion), aliased(QuizAnswer)
    answered_last = (
        select(tried.question)
        .join(its_answer, its_answer.try_question_id == tried.id)
        .where(its_answer.quiz_question_id == QuizQuestion.id, QuestionVerdict.verdict.is_(None))
        .order_by(its_answer.id.desc())
        .limit(1)
        .scalar_subquery()
    )
    questions = (
        await db.execute(
            select(
                QuizQuestion.concept_id,
                func.coalesce(TryQuestion.question, answered_last, QuizQuestion.question),
                QuestionVerdict.verdict,
                QuizAnswer.reason,
                QuizAnswer.hint,
                QuizAnswer.judged_at,
            )
            .join(Concept, Concept.id == QuizQuestion.concept_id)
            .join(Objective, Objective.id == Concept.objective_id)
            .outerjoin(QuestionVerdict, QuestionVerdict.quiz_question_id == QuizQuestion.id)
            .outerjoin(QuizAnswer, QuizAnswer.id == QuestionVerdict.answer_id)
            .outerjoin(TryQuestion, TryQuestion.id == QuizAnswer.try_question_id)
            .where(Objective.material_id == material_id)
            .order_by(QuizQuestion.concept_id, QuizQuestion.position)
        )
    ).all()
    verdicts: dict[int, list[LatestVerdict]] = defaultdict(list)
    for concept_id, asked, verdict, reason, hint, judged_at in questions:
        verdicts[concept_id].append(LatestVerdict(asked, verdict, reason, hint, judged_at))
    # The final assessment has the last word, and the new tries after it count for its questions.
    for concept in (c for a in assessments.values() for c in a.concepts):
        if concept.decided:
            verdicts[concept.concept.id] = [_assessed(slot) for slot in concept.decided]
    # A hidden word in a judge's text can be the concept's own word, which the passage holds.
    with_hidden_words = {
        concept_id
        for concept_id, latest in verdicts.items()
        if any(v.verdict in NOT_MOVE_ON and hidden_words(v.hint or v.reason or "") for v in latest)
    }
    own = {
        concept.id: own_words(concept.name, f"{passage.text}\n{passage.ocr_text}")
        for concept in await db.scalars(select(Concept).where(Concept.id.in_(with_hidden_words)))
        for passage in [await passage_of(db, material_id, concept)]
    }
    return PanelRows(concepts, verdicts, own)


def panel_of(
    rows: PanelRows,
    *,
    hidden: Collection[int],
    asked_now: Collection[int],
    unchecked: Mapping[int, int],
    workable: Collection[int],
    again: Collection[int],
    checkable: Collection[int],
    right_tries: Collection[int],
    decided: Collection[int],
) -> dict[int, PanelObjective]:
    """The panel, by the ID of the objective.

    The others hold IDs of concepts. A quiz that runs asks about the hidden ones, so nothing that a
    verdict changed shows. The final assessment or a new check asks about the asked_now ones, and
    only their hint hides, because it could help with an answer. Unchecked counts the answers of
    each one that Suro could not check. The learner can start to work on the workable ones, can try
    the again ones again, and can ask for a new check of the checkable ones. The newest answer on
    each of the right_tries is a right one to a new try. The final assessment decided the decided
    ones.
    """
    panel: dict[int, PanelObjective] = {}
    for objective, concept_id, name, unavailable, record, tries in rows.concepts:
        shown = panel.setdefault(
            objective.id,
            PanelObjective(
                title=objective.title,
                removed=objective.removed,
                explained=0,
                concept_count=0,
                concepts=[],
            ),
        )
        if concept_id is None:
            continue
        state = None if concept_id in hidden else record
        checked, mastery = state is not None, state == "mastery"
        verdicts = rows.verdicts.get(concept_id, [])
        missing = next((v for v in verdicts if v.verdict in NOT_MOVE_ON), None)
        concept = PanelConcept(
            id=concept_id,
            name=name,
            state="not_asked" if not checked else "explained" if mastery else "not_yet",
            move_ons=sum(v.verdict == "move_on" for v in verdicts) if checked else 0,
            question_count=len(verdicts),
            reason=learner_text(missing.hint, missing.reason, rows.own.get(concept_id, set()))
            if missing and checked and not mastery and concept_id not in asked_now
            else None,
            latest_try_right=False,
            open_question=None,
            verdict_date=max((v.judged_at for v in verdicts if v.judged_at), default=None)
            if mastery
            else None,
            unchecked_answers=0 if unavailable or mastery else unchecked.get(concept_id, 0),
            tries=(tries or 0) if checked else 0,
            decided=concept_id in decided,
            can_work=concept_id in workable,
            can_try_again=concept_id in again,
            can_check=concept_id in checkable,
        )
        if objective.removed:
            concept.state = "skipped"
        elif unavailable:
            concept.state, concept.reason = "unavailable", None
        concept.latest_try_right = concept.state == "not_yet" and concept_id in right_tries
        if concept.latest_try_right:
            still_open = missing or next((v for v in verdicts if v.verdict is None), None)
            concept.open_question = None if still_open is None else still_open.asked
        shown.concepts.append(concept)
        shown.explained += concept.state == "explained"
        shown.concept_count += concept.state != "unavailable"
    return panel
