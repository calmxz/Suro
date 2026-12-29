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

from suro.assessment.assessment_models import Asks, AssessmentAnswer, AssessmentQuestion
from suro.gap.gap_models import TryQuestion
from suro.judge.judging import NEW_QUESTION_AFTER, STUCK_AFTER, being_read, waits_for_verdict
from suro.judge.mastery import State, record_assessment
from suro.models import Concept, MasteryRecord, Objective, QuizAnswer, TutorConversation
from suro.quiz.quiz_queries import show_question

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
    # In the order in which Suro asks them. The last one can wait until no other question is open.
    questions: list[Asked]
    # The new tries that count for it, in order. They come after the final assessment decided.
    tries: list[NewTry]

    @property
    def asked(self) -> list[Asked]:
        return [q for q in self.questions if q.question.asked_at is not None]

    @property
    def last(self) -> Asked | None:
        """The newest question that the learner got."""
        return next(reversed(self.asked), None)

    @property
    def last_id(self) -> int | None:
        return None if self.last is None else self.last.question.id

    @property
    def last_answer(self) -> AssessmentAnswer | None:
        """None: the learner got no question yet, or has not answered the newest one."""
        return None if self.last is None else self.last.answer

    @property
    def written(self) -> AssessmentQuestion | None:
        """The question that comes next, once it is written.

        After an answer, only a question that this answer brought can come. A question from before
        the answer does not know what the learner missed: see ADR 0032.
        """
        waiting = (q.question for q in self.questions if q.question.asked_at is None)
        return next((question for question in waiting if question.follows_id == self.last_id), None)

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

    def unchecked(self, now: datetime) -> QuizAnswer | None:
        """The answer of the newest try, if Suro could not check it and does not read it now."""
        last = self.tries[-1].answer if self.tries else None
        if last is None or last.verdict is not None or being_read(last, now):
            return None
        return last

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
        if self.last is None:
            return True
        last = self.last_answer
        return last is not None and (last.verdict == "probe" or last.failure in NEW_QUESTION_AFTER)

    def writing_lost_at(self, now: datetime) -> datetime | None:
        """While a call in the background writes the next question, the time when it is lost."""
        last = self.last_answer
        if last is None or last.writing_started_at is None or self.written is not None:
            return None
        lost_at = last.writing_started_at + STUCK_AFTER
        return lost_at if self.wants_question() and now < lost_at else None

    def needs_writing(self, now: datetime) -> bool:
        """It wants a question that nobody wrote yet, and that no call writes now."""
        return self.wants_question() and self.written is None and self.writing_lost_at(now) is None

    def waits(self) -> bool:
        """The latest answer waits for its verdict: Suro reads it, or can read it again."""
        last = self.last_answer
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

    @property
    def tries(self) -> list[NewTry]:
        """The new tries after the result, in order. A try for two slots is here once."""
        tries = {t for slot in self.decided for t in slot.tries}
        return sorted(tries, key=lambda t: t.question.id)

    def unchecked(self, now: datetime) -> int:
        """The newest answers that Suro could not check. An answer for two slots counts once."""
        return len({slot.unchecked(now) for slot in self.decided} - {None})

    def not_shown(self) -> list[AssessmentAnswer | QuizAnswer]:
        """The latest answers that did not show their part of the concept.

        One answer to a new try can be the latest one of two slots. It is here once.
        """
        latest = dict.fromkeys(slot.latest[1] for slot in self.decided if slot.latest is not None)
        return [answer for answer in latest if answer.verdict != "move_on"]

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
        return next((slot.written for slot in [*first, *after] if slot.written is not None), None)

    def to_write(self, now: datetime) -> list[Slot]:
        """The slots that need a question that nobody wrote yet, and that no call writes now."""
        return [slot for slot in self.open_slots if slot.needs_writing(now)]

    def slot_after(self, question_id: int) -> Slot | None:
        """The slot that waits for a question after this one. None: the answers decided without it.

        Unlike to_write, it also finds the slot of a concept that became unavailable during the
        call: the question is paid for, and "Try again" can show it.
        """
        slots = (s for c in self.concepts if c.result() is None for s in c.slots)
        after = (s for s in slots if s.last_id == question_id)
        return next((s for s in after if s.wants_question() and s.written is None), None)

    def writing_lost_at(self, now: datetime) -> datetime | None:
        """The same for the objective: the time when the last such call is lost."""
        times = (slot.writing_lost_at(now) for slot in self.open_slots)
        return max((time for time in times if time is not None), default=None)

    def waits(self) -> bool:
        return any(slot.waits() for slot in self._unrecorded)

    def needs_writing(self, now: datetime) -> bool:
        """Nothing goes on until the learner asks for another question."""
        return (
            self.open_slot() is None
            and not self.waits()
            and self.writing_lost_at(now) is None
            and bool(self.to_write(now))
        )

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
    tries: dict[int, list[NewTry]] = defaultdict(list)
    for new, answer in await db.execute(
        select(TryQuestion, QuizAnswer)
        .outerjoin(QuizAnswer, QuizAnswer.try_question_id == TryQuestion.id)
        .where(
            TryQuestion.concept_id.in_([concept.id for concept, _ in rows]),
            TryQuestion.assessment_question_id.is_not(None),
        )
        .order_by(TryQuestion.id)
    ):
        for id_ in new.assessment_question_ids:
            tries[id_].append(NewTry(new, answer))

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
