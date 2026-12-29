"""Code's rules for the work on a gap: which concept can get a new try, and which.

A concept has three tries. The quiz is the first one, and after the final assessment, that one is
the first: see ADR 0029. Each new try is one question that the
tutor writes. The routes and the screen read the same rules, so the screen never offers a try
that a route refuses.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from suro.assessment.assessment_models import AssessmentQuestion
from suro.assessment.assessment_rules import Assessment, NewTry, Slot, assessments_of
from suro.gap.gap_models import TryQuestion
from suro.judge.judge import TRIES
from suro.judge.judging import NEW_QUESTION_AFTER, being_read
from suro.models import (
    Concept,
    ConversationState,
    MasteryRecord,
    QuestionVerdict,
    QuizAnswer,
    QuizQuestion,
    TutorConversation,
)
from suro.quiz.quiz_queries import QuizItem, answers_of, next_item, open_item, quiz_order

GAP_STATES: tuple[ConversationState, ...] = ("gap_unclear", "gap_question", "gap_last")
# The states of a conversation whose quiz started. Each one after "quiz" comes after its end.
QUIZ_STATES: tuple[ConversationState, ...] = ("quiz", *GAP_STATES, "on_break")
# The states that come after the end of the quiz.
AFTER_QUIZ: tuple[ConversationState, ...] = (*QUIZ_STATES[1:], "assessment")
# The states in which the tutor explains the concept next.
EXPLAIN_STATES: tuple[ConversationState, ...] = ("gap_unclear", "gap_last")
# The states between two objectives. "quiz" only once it is over.
WORK_STATES: tuple[ConversationState, ...] = ("quiz", "on_break")
# The same, with an objective whose quiz did not start or has no question. From these, the learner
# can work on a gap, try a concept again after a refusal, or ask for a new check.
AGAIN_STATES: tuple[ConversationState, ...] = (*WORK_STATES, "ended")
# The states in which the learner can leave a concept after "Try again": before its quiz.
LEAVE_STATES: tuple[ConversationState, ...] = ("teaching", "ended")
# The fields of the tutor's reply that a question for a new try needs.
TRY_FIELDS = ("new_try_question", "short_answer", "mastery_criterion")
NOT_MOVE_ON = ("probe", "reteach")


@dataclass(frozen=True)
class LatestQuestionVerdict:
    """A question that a new try can count for, with its latest verdict and the judge's reason."""

    # Of the quiz, or of the final assessment: see GapConcept.by_assessment.
    question_id: int
    # The question that the answer with the latest verdict answered: that one, or the question of a
    # new try.
    asked: str
    verdict: str | None
    reason: str | None


@dataclass(frozen=True)
class Answered:
    """An answer on a concept, with the questions that it counts for."""

    # Of the quiz, or of the final assessment: see GapConcept.by_assessment.
    question_ids: list[int]
    answer: QuizAnswer
    # The question that the learner answered.
    asked: str


@dataclass(frozen=True, kw_only=True)
class GapConcept:
    """A concept of the quizzed objective, with what code needs for a new try on it."""

    id: int
    name: str
    # "gap", "mastery", or None for a concept that is not checked.
    state: str | None
    tries: int
    # The quiz questions, or the questions of the final assessment once it decided the concept.
    questions: list[LatestQuestionVerdict]
    # The newest question of a new try that no verdict counted yet, and its answer if it has one.
    # A question from before the final assessment does not come back after it.
    pending: TryQuestion | None
    pending_answer: QuizAnswer | None
    # The second try got a verdict other than move on, so the learner must say what is unclear.
    no_move_on_at_second_try: bool
    # An answer on the concept waits for its verdict: Suro reads it, or its call was lost.
    waiting: bool
    # The conversation can ask a new try: see can_ask_new_tries.
    can_ask: bool
    unavailable: bool
    # The refusal that made it unavailable was in the final assessment.
    refused_in_assessment: bool
    for_later: bool
    # The final assessment decided the concept, so the quiz does not count any more.
    by_assessment: bool
    # A question on the concept has an answer, so the learner knows the concept.
    answered: bool
    # The newest answer of the first question that needs a new one: the judge refused the answer, or
    # its reply was too long. The new question counts for the same ones and the same try.
    failed: Answered | None

    @property
    def not_shown(self) -> list[LatestQuestionVerdict]:
        """The questions whose latest answer did not show the idea yet.

        The next try counts for each of them: see ADR 0034.
        """
        return [q for q in self.questions if q.verdict in NOT_MOVE_ON]

    def can_try(self) -> bool:
        """A new try can start on the concept, or its open question can show again.

        Each quiz question of the concept needs a verdict first, so that a try counts for each
        open one. The final assessment can decide with a question that Suro could not check.
        """
        return (
            self.can_ask
            and not self.unavailable
            and self.state == "gap"
            and self.tries < TRIES
            and (self.by_assessment or all(q.verdict is not None for q in self.questions))
            and bool(self.not_shown)
            and self.pending_answer is None
        )

    def can_teach_again(self) -> bool:
        """The concept has no try left, and the tutor can teach it again in full."""
        return (
            self.can_ask
            and not self.unavailable
            and self.state == "gap"
            and self.tries >= TRIES
            and not self.waiting
        )

    def question_waits(self) -> bool:
        """The concept has a question of the tutor that the learner left with no answer.

        Nothing waits on a concept at mastery.
        """
        return (
            self.pending is not None
            and self.pending_answer is None
            and not self.unavailable
            and self.state != "mastery"
        )

    def workable(self) -> bool:
        """The learner can start to work on the concept: a new try, or the full teaching."""
        return self.question_waits() or self.can_try() or self.can_teach_again()

    def again(self) -> Literal["teach", "question", "assess"] | None:
        """What a new call can do after a refusal: teach the concept, or write a new question.

        Suro teaches a concept that it never explained. "assess" is for a refusal in the final
        assessment. None: no call failed, a question waits, or the concept is at mastery.
        """
        if self.unavailable and self.refused_in_assessment:
            return "assess"
        if self.state == "mastery" and not self.unavailable:
            return None
        if self.unavailable and not self.answered:
            return "teach"
        if self.failed is not None and self.can_ask and not self.question_waits():
            return "question"
        return None

    def can_check(self, *, complete: bool) -> bool:
        """The learner can ask for a new check: see ADR 0029.

        Complete says whether the session is. Before that, a check is only for a concept that no
        new try can close.
        """
        if not self.by_assessment or self.unavailable:
            return False
        if self.waiting or self.pending_answer is not None:
            # A late verdict on the answer of a try would count against the result of the check.
            return False
        if self.state == "mastery":
            return complete
        return not (self.can_try() or self.question_waits())

    def close(self) -> bool:
        """Each latest verdict of the concept with no move on is a probe."""
        return all(answer.verdict == "probe" for answer in self.not_shown)


def quiz_over(items: list[QuizItem], answers: list[QuizAnswer], now: datetime) -> bool:
    """Every quiz question has an answer, and Suro reads no answer of the quiz itself.

    An answer of a new try that Suro reads does not hide the results of the quiz, and neither does
    an answer of the quiz after "Try again", or on a concept that the final assessment decided.
    """
    counting = {i.question.id for i in items if not i.decided}
    return open_item(items, answers) is None and not any(
        a.try_question_id is None
        and not a.after_results
        and a.quiz_question_id in counting
        and being_read(a, now)
        for a in answers
    )


@dataclass(frozen=True)
class QuizState:
    """A quiz of the material that started, with its answers so far."""

    conversation: TutorConversation
    items: list[QuizItem]
    answers: list[QuizAnswer]
    over: bool

    def next_can_open(self) -> bool:
        """The learner is between two objectives. A gap that waits does not hold the next one."""
        return self.over and self.conversation.state in WORK_STATES


async def quiz_state(db: AsyncSession, conversation: TutorConversation, now: datetime) -> QuizState:
    items = await quiz_order(db, conversation.objective_id)
    answers = await answers_of(db, conversation.id)
    return QuizState(conversation, items, answers, quiz_over(items, answers, now))


async def objective_over(db: AsyncSession, conversation: TutorConversation, now: datetime) -> bool:
    """The learner is between two objectives, so the next one can open.

    An objective whose quiz has no question to ask has no quiz to wait for. It has no such question,
    or each concept is unavailable.
    """
    if conversation.state == "ended":
        return await next_item(db, conversation) is None
    if conversation.state not in WORK_STATES:
        return False
    return (await quiz_state(db, conversation, now)).next_can_open()


def can_open_again(current: TutorConversation, *, over: bool) -> bool:
    """No question is open, so the learner can try a concept again or ask for a new check.

    That is between two objectives, when the current one is over, and after the teaching and before
    the quiz. The learner first ends the quiz on the concept of an earlier "Try again".
    """
    return current.gap_concept_id is None and (over or current.state == "ended")


async def conversation_with(
    db: AsyncSession, material_id: int, concept_id: int, states: Sequence[ConversationState]
) -> TutorConversation | None:
    """The conversation on the objective of the concept, locked, if it is in one of the states."""
    return await db.scalar(
        select(TutorConversation)
        .join(Concept, Concept.objective_id == TutorConversation.objective_id)
        .where(
            Concept.id == concept_id,
            TutorConversation.material_id == material_id,
            TutorConversation.state.in_(states),
        )
        .with_for_update(of=TutorConversation)
    )


async def quizzes_of(db: AsyncSession, material_id: int, now: datetime) -> list[QuizState]:
    conversations = (
        await db.scalars(
            select(TutorConversation)
            .where(
                TutorConversation.material_id == material_id,
                TutorConversation.state.in_(QUIZ_STATES),
            )
            .order_by(TutorConversation.id)
        )
    ).all()
    return [await quiz_state(db, conversation, now) for conversation in conversations]


def can_ask_new_tries(conversation: TutorConversation) -> bool:
    """The reply format that the conversation saved at its start has the fields of a new try.

    A conversation never changes its reply format, so an older one cannot work on a gap.
    """
    properties = json.loads(conversation.reply_format)["properties"]
    return all(name in properties for name in TRY_FIELDS)


async def gap_concepts(
    db: AsyncSession,
    conversation: TutorConversation,
    answers: list[QuizAnswer],
    assessments: Mapping[int, Assessment],
) -> list[GapConcept]:
    """The concepts of the conversation's objective in order, with their tries.

    The answers are those of the conversation, and the assessments are those of its material.
    """
    concepts = (
        await db.execute(
            select(
                Concept.id,
                Concept.name,
                Concept.unavailable,
                Concept.refused_in_assessment,
                Concept.for_later,
                MasteryRecord.state,
                MasteryRecord.tries,
            )
            .outerjoin(MasteryRecord, MasteryRecord.concept_id == Concept.id)
            .where(Concept.objective_id == conversation.objective_id)
            .order_by(Concept.position)
        )
    ).all()
    questions = (
        await db.execute(
            select(
                QuizQuestion,
                TryQuestion.question,
                QuestionVerdict.verdict,
                QuizAnswer.reason,
            )
            .join(Concept, Concept.id == QuizQuestion.concept_id)
            .outerjoin(QuestionVerdict, QuestionVerdict.quiz_question_id == QuizQuestion.id)
            .outerjoin(QuizAnswer, QuizAnswer.id == QuestionVerdict.answer_id)
            .outerjoin(TryQuestion, TryQuestion.id == QuizAnswer.try_question_id)
            .where(Concept.objective_id == conversation.objective_id)
            .order_by(QuizQuestion.position)
        )
    ).all()
    try_questions = (
        await db.scalars(
            select(TryQuestion)
            .where(TryQuestion.conversation_id == conversation.id)
            .order_by(TryQuestion.id)
        )
    ).all()
    results: dict[int, list[LatestQuestionVerdict]] = {}
    for question, tried, verdict, reason in questions:
        results.setdefault(question.concept_id, []).append(
            LatestQuestionVerdict(
                question.id,
                tried or question.question,
                verdict,
                reason,
            )
        )
    asked_in_quiz = {question.id: question for question, *_ in questions}
    answer_of_try = {a.try_question_id: a for a in answers}
    can_ask = can_ask_new_tries(conversation)
    assessment = assessments.get(conversation.objective_id)
    assessed = {} if assessment is None else {c.concept.id: c for c in assessment.concepts}
    gaps = []
    for concept_id, name, unavailable, refused_in_assessment, for_later, state, tries in concepts:
        decided = assessed[concept_id].decided if concept_id in assessed else []
        if decided:
            # The question writer can leave out one question of a procedure.
            of_concept = [_latest_of(slot) for slot in decided if slot.asked]
            new = assessed[concept_id].tries
            answered = [
                Answered(t.question.assessment_question_ids, t.answer, t.question.question)
                for t in new
                if t.answer is not None
            ]
        else:
            of_concept = results.get(concept_id, [])
            of_tries = [t for t in try_questions if t.concept_id == concept_id]
            new = [NewTry(t, answer_of_try.get(t.id)) for t in of_tries]
            tries_by_id = {t.id: t for t in of_tries}
            answered = []
            for a in answers:
                quizzed = asked_in_quiz.get(a.quiz_question_id or 0)
                if quizzed is None or quizzed.concept_id != concept_id:
                    continue
                tried = tries_by_id.get(a.try_question_id or 0)
                ids = [quizzed.id] if tried is None else tried.quiz_question_ids
                answered.append(Answered(ids, a, (tried or quizzed).question))
        newest = new[-1] if new else None
        if newest is not None and newest.answer is not None and newest.answer.verdict is not None:
            newest = None
        gaps.append(
            GapConcept(
                id=concept_id,
                name=name,
                state=state,
                tries=tries or 0,
                questions=of_concept,
                pending=None if newest is None else newest.question,
                pending_answer=None if newest is None else newest.answer,
                no_move_on_at_second_try=any(
                    t.question.try_number == 2
                    and t.answer is not None
                    and t.answer.verdict in NOT_MOVE_ON
                    for t in new
                ),
                waiting=any(
                    a.answer.verdict is None and a.answer.failure is None for a in answered
                ),
                can_ask=can_ask,
                unavailable=unavailable,
                refused_in_assessment=refused_in_assessment,
                for_later=for_later,
                by_assessment=bool(decided),
                answered=bool(decided or answered),
                failed=_failed(of_concept, answered),
            )
        )
    return gaps


def _latest_of(slot: Slot) -> LatestQuestionVerdict:
    question = slot.asked[-1].question
    if slot.latest is None:
        return LatestQuestionVerdict(question.id, question.question, None, None)
    asked, answer = slot.latest
    return LatestQuestionVerdict(question.id, asked, answer.verdict, answer.reason)


def _failed(questions: list[LatestQuestionVerdict], answered: list[Answered]) -> Answered | None:
    """The answered ones are the answers on the concept in order."""
    # The last one of each question is its newest.
    newest = {id_: a for a in answered for id_ in a.question_ids}
    for q in questions:
        a = newest.get(q.question_id)
        if a and a.answer.verdict is None and a.answer.failure in NEW_QUESTION_AFTER:
            return a
    return None


async def gap_concept(
    db: AsyncSession, conversation: TutorConversation, concept_id: int | None
) -> GapConcept:
    """One concept of the conversation's objective."""
    answers = await answers_of(db, conversation.id)
    assessments = await assessments_of(db, conversation.material_id)
    gaps = await gap_concepts(db, conversation, answers, assessments)
    return next(gap for gap in gaps if gap.id == concept_id)


async def concept_in_work(db: AsyncSession, conversation: TutorConversation) -> GapConcept:
    """The concept that the learner works on, in the states that start with "gap_"."""
    return await gap_concept(db, conversation, conversation.gap_concept_id)


async def earlier_questions(db: AsyncSession, concept_id: int) -> list[str]:
    """Each question on the concept that the learner got: of the quiz, the checks, and new tries.

    After a pause, the conversation that the tutor gets can lack them.
    """
    answered = exists().where(QuizAnswer.quiz_question_id == QuizQuestion.id)
    of_quiz = (
        select(QuizQuestion.question)
        .where(QuizQuestion.concept_id == concept_id, answered)
        .order_by(QuizQuestion.position)
    )
    of_checks = (
        select(AssessmentQuestion.question)
        .where(
            AssessmentQuestion.concept_id == concept_id, AssessmentQuestion.asked_at.is_not(None)
        )
        .order_by(AssessmentQuestion.id)
    )
    of_tries = (
        select(TryQuestion.question)
        .where(TryQuestion.concept_id == concept_id)
        .order_by(TryQuestion.id)
    )
    return [text for query in (of_quiz, of_checks, of_tries) for text in await db.scalars(query)]
