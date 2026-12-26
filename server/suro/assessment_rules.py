"""Code's rules of the final assessment: which question comes next, and what the answers showed.

Every reader works them out from the saved questions and answers: see ADR 0028. A later check of
one concept follows the same rules: see ADR 0029.
"""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select, true
from sqlalchemy.ext.asyncio import AsyncSession

from suro.assessment_models import Asks, AssessmentAnswer, AssessmentQuestion
from suro.judging import NEW_QUESTION_AFTER, being_read, waits_for_verdict
from suro.mastery import State, record_assessment
from suro.models import (
    Concept,
    MasteryRecord,
    Objective,
    QuizAnswer,
    TryQuestion,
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
class NewTry:
    """A question of the tutor for a new try, and its answer."""

    question: TryQuestion
    answer: QuizAnswer | None


@dataclass(frozen=True)
class Slot:
    """One question of the assessment on a concept, with each question that stood for it."""

    concept: Concept
    asks: Asks
    # In the order in which Suro asks them. The last ones can be in reserve.
    questions: list[Asked]
    # The new tries that count for it, in order. They come after the final assessment decided.
    tries: list[NewTry]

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

    @property
    def latest(self) -> tuple[str, AssessmentAnswer | QuizAnswer] | None:
        """The newest answer that got a verdict, with its question. None: no answer got one."""
        tried = [
            (t.question.question, t.answer)
            for t in self.tries
            if t.answer is not None and t.answer.verdict is not None
        ]
        return next(reversed([*self.judged, *tried]), None)

    def unchecked(self, now: datetime) -> bool:
        """Suro could not check the answer of the newest try, and does not read it now."""
        last = self.tries[-1].answer if self.tries else None
        return last is not None and last.verdict is None and not being_read(last, now)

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
    # The slots that wait for their result: those of the final assessment, or of a later check that
    # started. Empty once the result is there.
    slots: list[Slot]
    # The slots that say what the learner showed: those of the final assessment, or of the latest
    # check with a result. Empty until the final assessment decides.
    decided: list[Slot]
    # The number of the check that waits for its result, or of the next one.
    check_number: int

    def new_check(self) -> list[Slot]:
        """The slots of a check that did not start: see AssessedConcept.slots."""
        return [Slot(self.concept, asks, [], []) for asks in asks_of(self.concept)]

    def not_shown(self) -> list[tuple[str, AssessmentAnswer | QuizAnswer]]:
        """The latest answers that did not show their part of the concept, each with its question."""
        latest = [slot.latest for slot in self.decided]
        return [found for found in latest if found is not None and found[1].verdict != "move_on"]

    def state(self) -> State:
        """The state after the new tries: each slot needs a move on."""
        latest = [slot.latest for slot in self.decided]
        shown = all(found is not None and found[1].verdict == "move_on" for found in latest)
        return "mastery" if shown else "gap"

    def result(self) -> State | None:
        """One gap decides. A procedure or a calculation needs a move on for both questions."""
        if not self.slots:
            return None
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
        return [c for c in self.concepts if c.slots and not c.concept.unavailable]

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
        return [slot for c in self.concepts for slot in c.slots]

    @property
    def answers(self) -> list[AssessmentAnswer]:
        """The answers on the concepts whose result is not recorded yet."""
        asked = (q for slot in self._unrecorded for q in slot.asked)
        return [q.answer for q in asked if q.answer is not None]

    def open_slot(self) -> Slot | None:
        """The slot whose latest question is open. The learner sees that question."""
        return next((s for s in self._unrecorded if s.asked and s.asked[-1].answer is None), None)

    @property
    def check_on(self) -> str | None:
        """The concept of the check that runs, by name. None in the final assessment itself.

        A concept that became unavailable in its check can still wait for a result, so the newest
        question tells.
        """
        asked = [(q.question, slot) for slot in self._unrecorded for q in slot.asked]
        if not asked:
            return None
        question, slot = max(asked, key=lambda entry: entry[0].id)
        return slot.concept.name if question.check_number > 1 else None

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
    rows = (
        await db.execute(
            select(Concept, MasteryRecord.assessed_at)
            .join(Objective, Objective.id == Concept.objective_id)
            .outerjoin(MasteryRecord, MasteryRecord.concept_id == Concept.id)
            .where(Objective.material_id == material_id, ~Objective.removed)
            .order_by(Objective.position, Concept.position)
        )
    ).all()
    questions: dict[tuple[int, int, Asks], list[Asked]] = defaultdict(list)
    # When each check of a concept started, by its number.
    checks: dict[int, dict[int, datetime]] = defaultdict(dict)
    for question, answer in await db.execute(
        select(AssessmentQuestion, AssessmentAnswer)
        .outerjoin(AssessmentAnswer, AssessmentAnswer.question_id == AssessmentQuestion.id)
        .where(AssessmentQuestion.concept_id.in_([concept.id for concept, *_ in rows]))
        .order_by(AssessmentQuestion.id)
    ):
        key = question.concept_id, question.check_number, question.asks
        questions[key].append(Asked(question, answer))
        checks[question.concept_id].setdefault(question.check_number, question.created_at)
    tries: dict[int | None, list[NewTry]] = defaultdict(list)
    for new, answer in await db.execute(
        select(TryQuestion, QuizAnswer)
        .outerjoin(QuizAnswer, QuizAnswer.try_question_id == TryQuestion.id)
        .where(
            TryQuestion.concept_id.in_([concept.id for concept, _ in rows]),
            TryQuestion.assessment_question_id.is_not(None),
        )
        .order_by(TryQuestion.id)
    ):
        tries[new.assessment_question_id].append(NewTry(new, answer))

    def slots_of(concept: Concept, number: int) -> list[Slot]:
        slots = []
        for asks in asks_of(concept):
            of_slot = questions.get((concept.id, number, asks), [])
            # Each try counts for the last question of the slot.
            tried = [t for q in of_slot for t in tries[q.question.id]]
            slots.append(Slot(concept, asks, of_slot, tried))
        return slots

    found: dict[int, Assessment] = {}
    for concept, assessed_at in rows:
        started = checks[concept.id]
        number = max(started, default=1)
        if assessed_at is None:
            assessed = AssessedConcept(concept, slots_of(concept, number), [], number)
        elif started[number] > assessed_at:
            before = slots_of(concept, number - 1)
            assessed = AssessedConcept(concept, slots_of(concept, number), before, number)
        else:
            assessed = AssessedConcept(concept, [], slots_of(concept, number), number + 1)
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
            what="quiz question of the final assessment"
            if question.check_number == 1
            else "question of a new check",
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
