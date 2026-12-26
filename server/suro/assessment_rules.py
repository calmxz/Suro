"""Code's rules of the final assessment: which question comes next, and what the answers showed.

Every reader works them out from the saved questions and answers: see ADR 0028.
"""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select, true
from sqlalchemy.ext.asyncio import AsyncSession

from suro.assessment_models import Asks, AssessmentAnswer, AssessmentQuestion
from suro.judging import NEW_QUESTION_AFTER, waits_for_verdict
from suro.mastery import State, record_assessment
from suro.models import (
    Concept,
    MasteryRecord,
    Objective,
    QuestionVerdict,
    QuizAnswer,
    QuizQuestion,
    TutorConversation,
)
from suro.quiz_queries import show_question

# The probes that a question can get. After the first one, the learner gets one more question.
PROBES = 2


@dataclass(frozen=True)
class Asked:
    question: AssessmentQuestion
    answer: AssessmentAnswer | None


@dataclass(frozen=True)
class Slot:
    """One question of the assessment on a concept, with each question that stood for it."""

    concept: Concept
    asks: Asks
    # In the order in which Suro asks them. The last ones can be in reserve.
    questions: list[Asked]

    @property
    def asked(self) -> list[Asked]:
        return [q for q in self.questions if q.question.asked_at is not None]

    @property
    def reserve(self) -> AssessmentQuestion | None:
        return next((q.question for q in self.questions if q.question.asked_at is None), None)

    @property
    def judged(self) -> list[tuple[str, AssessmentAnswer]]:
        """Each answer that got a verdict, with the question that it answered."""
        return [
            (q.question.question, q.answer)
            for q in self.asked
            if q.answer is not None and q.answer.verdict is not None
        ]

    def result(self) -> State | None:
        """None while the answers do not decide yet."""
        verdicts = [answer.verdict for _, answer in self.judged]
        if "reteach" in verdicts or verdicts.count("probe") >= PROBES:
            return "gap"
        return "mastery" if "move_on" in verdicts else None

    def wants_question(self) -> bool:
        """The learner needs a question: the first one, one more, or one in place of another."""
        if self.result() is not None:
            return False
        if not self.asked:
            return True
        last = self.asked[-1].answer
        return last is not None and (last.verdict == "probe" or last.failure in NEW_QUESTION_AFTER)

    def needs_writing(self) -> bool:
        """It wants a question that nobody wrote yet."""
        return self.wants_question() and self.reserve is None

    def waits(self) -> bool:
        """The latest answer waits for its verdict: Suro reads it, or can read it again."""
        last = self.asked[-1].answer if self.asked else None
        return last is not None and waits_for_verdict(last)


@dataclass(frozen=True)
class AssessedConcept:
    concept: Concept
    slots: list[Slot]
    # When the final assessment decided the state of the concept. None: it did not yet.
    assessed_at: datetime | None
    # The time of the newest answer among those with the latest verdict on each quiz question.
    quizzed_at: datetime | None

    @property
    def has_last_word(self) -> bool:
        """The final assessment decided the concept, and no answer on a new try came after it."""
        at = self.assessed_at
        return at is not None and (self.quizzed_at is None or self.quizzed_at <= at)

    def not_shown(self) -> list[tuple[str, AssessmentAnswer]]:
        """The answers that made the concept a gap, each with its question."""
        return [slot.judged[-1] for slot in self.slots if slot.result() == "gap"]

    def result(self) -> State | None:
        """One gap decides. A procedure or a calculation needs a move on for both questions."""
        results = [slot.result() for slot in self.slots]
        if "gap" in results:
            return "gap"
        return None if None in results else "mastery"


@dataclass(frozen=True)
class Assessment:
    """The final assessment of one objective."""

    concepts: list[AssessedConcept]

    @property
    def due(self) -> list[AssessedConcept]:
        """The concepts that Suro can ask and whose result is not recorded yet."""
        return [c for c in self.concepts if c.assessed_at is None and not c.concept.unavailable]

    @property
    def open_slots(self) -> list[Slot]:
        """The slots of each concept that the answers do not decide yet."""
        return [slot for c in self.due if c.result() is None for slot in c.slots]

    @property
    def _unrecorded(self) -> list[Slot]:
        """The slots of each concept with no result yet, also of an unavailable one.

        Each answer gets its verdict before the results: a reteach decides a concept, also after a
        refusal on its other question.
        """
        return [slot for c in self.concepts if c.assessed_at is None for slot in c.slots]

    @property
    def answers(self) -> list[AssessmentAnswer]:
        """The answers on the concepts whose result is not recorded yet."""
        asked = (q for slot in self._unrecorded for q in slot.asked)
        return [q.answer for q in asked if q.answer is not None]

    def open_slot(self) -> Slot | None:
        """The slot whose latest question is open. The learner sees that question."""
        slots = (slot for c in self.concepts for slot in c.slots)
        return next((s for s in slots if s.asked and s.asked[-1].answer is None), None)

    def next_question(self) -> AssessmentQuestion | None:
        """The question to ask next: each first question, and then the ones that follow an answer.

        Each first question comes, also after a reteach on the other one, so the screen tells
        nothing of a verdict before the end.
        """
        first = [slot for c in self.due for slot in c.slots if not slot.asked]
        after = [slot for slot in self.open_slots if slot.wants_question()]
        return next((slot.reserve for slot in [*first, *after] if slot.reserve is not None), None)

    def to_write(self) -> list[Slot]:
        """The slots that need a question that nobody wrote yet."""
        return [slot for slot in self.open_slots if slot.needs_writing()]

    def waits(self) -> bool:
        return any(slot.waits() for slot in self._unrecorded)

    def needs_writing(self) -> bool:
        """Nothing goes on until Suro writes another question."""
        return self.open_slot() is None and not self.waits() and bool(self.to_write())

    def over(self) -> bool:
        return self.open_slot() is None and not self.waits() and not self.open_slots


def asks_of(concept: Concept) -> tuple[Asks, ...]:
    return ("use", "why") if concept.kind == "procedure_or_calculation" else ("use",)


async def assessments_of(db: AsyncSession, material_id: int) -> dict[int, Assessment]:
    """The final assessment of each objective that the learner kept, in order, by its ID."""
    quizzed_at = (
        select(func.max(QuizAnswer.created_at))
        .join(QuestionVerdict, QuestionVerdict.answer_id == QuizAnswer.id)
        .join(QuizQuestion, QuizQuestion.id == QuestionVerdict.quiz_question_id)
        .where(QuizQuestion.concept_id == Concept.id)
        .correlate(Concept)
        .scalar_subquery()
    )
    rows = (
        await db.execute(
            select(Concept, MasteryRecord.assessed_at, quizzed_at)
            .join(Objective, Objective.id == Concept.objective_id)
            .outerjoin(MasteryRecord, MasteryRecord.concept_id == Concept.id)
            .where(Objective.material_id == material_id, ~Objective.removed)
            .order_by(Objective.position, Concept.position)
        )
    ).all()
    questions: dict[tuple[int, Asks], list[Asked]] = defaultdict(list)
    for question, answer in await db.execute(
        select(AssessmentQuestion, AssessmentAnswer)
        .outerjoin(AssessmentAnswer, AssessmentAnswer.question_id == AssessmentQuestion.id)
        .where(AssessmentQuestion.concept_id.in_([concept.id for concept, *_ in rows]))
        .order_by(AssessmentQuestion.id)
    ):
        questions[question.concept_id, question.asks].append(Asked(question, answer))
    found: dict[int, Assessment] = {}
    for concept, assessed_at, last_quizzed_at in rows:
        slots = [
            Slot(concept, asks, questions.get((concept.id, asks), [])) for asks in asks_of(concept)
        ]
        assessed = AssessedConcept(concept, slots, assessed_at, last_quizzed_at)
        found.setdefault(concept.objective_id, Assessment([])).concepts.append(assessed)
    return found


def next_due(assessments: Mapping[int, Assessment]) -> int | None:
    """The objective whose questions come next. None: every one has had its final assessment."""
    return next((id_ for id_, assessment in assessments.items() if assessment.due), None)


async def complete_sessions(db: AsyncSession, material_id: int | None = None) -> set[int]:
    """The materials whose every concept has a move on in the final assessment, or after it.

    A skipped concept does not count, and neither does an unavailable one. With an ID, it looks at
    that material only.
    """
    explained = (MasteryRecord.state == "mastery") & MasteryRecord.assessed_at.is_not(None)
    of = Objective.material_id == material_id if material_id is not None else true()
    return set(
        await db.scalars(
            select(Objective.material_id)
            .join(Concept, Concept.objective_id == Objective.id)
            .outerjoin(MasteryRecord, MasteryRecord.concept_id == Concept.id)
            .where(of, ~Objective.removed, ~Concept.unavailable)
            .group_by(Objective.material_id)
            .having(func.bool_and(func.coalesce(explained, False)))
        )
    )


async def go_on(
    db: AsyncSession,
    conversation: TutorConversation,
    now: datetime,
    *,
    message_id: UUID | None = None,
) -> None:
    """Shows the next question, or ends the assessment of the objective with its results.

    The conversation is locked. It changes nothing while a question is open, while an answer waits
    for its verdict, or while Suro must write another question first.
    """
    await db.flush()
    assessment = (await assessments_of(db, conversation.material_id))[conversation.objective_id]
    if assessment.open_slot() is not None:
        return
    question = assessment.next_question()
    if question is not None:
        question.asked_at = now
        concept = await db.get_one(Concept, question.concept_id)
        await show_question(
            db,
            conversation.id,
            concept.name,
            question.question,
            now,
            what="quiz question of the final assessment",
            message_id=message_id,
        )
    elif assessment.over():
        await _record(db, assessment, now)
        quizzed = (
            select(QuizAnswer.id).where(QuizAnswer.conversation_id == conversation.id).limit(1)
        )
        conversation.state = "ended" if await db.scalar(quizzed) is None else "quiz"


async def _record(db: AsyncSession, assessment: Assessment, now: datetime) -> None:
    """The results of the objective. They have the last word on each concept."""
    for assessed in assessment.due:
        state = assessed.result()
        if state is not None:
            await record_assessment(db, assessed.concept.id, state, now)
