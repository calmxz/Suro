"""Code's rules for the work on a gap after a quiz: which concept can get a new try, and which.

A concept has three tries. The quiz is the first, and each new try is one question that the
tutor writes. The routes and the screen read the same rules, so the screen never offers a try
that a route refuses.
"""

import json
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from suro.judge import TRIES
from suro.judging import being_read
from suro.models import (
    Concept,
    ConversationState,
    MasteryRecord,
    QuestionVerdict,
    QuizAnswer,
    QuizQuestion,
    TryQuestion,
    TutorConversation,
)
from suro.quiz_queries import QuizItem, answers_of, open_item, quiz_order

GAP_STATES: tuple[ConversationState, ...] = ("gap_unclear", "gap_question", "gap_last")
# The states of a conversation whose quiz started. Each one after "quiz" comes after its end.
QUIZ_STATES: tuple[ConversationState, ...] = ("quiz", *GAP_STATES, "on_break")
# The states that come after the end of the quiz.
AFTER_QUIZ = QUIZ_STATES[1:]
# The states in which the tutor explains the concept next.
EXPLAIN_STATES: tuple[ConversationState, ...] = ("gap_unclear", "gap_last")
# The states from which the learner can start to work on a gap. "quiz" only once it is over.
WORK_STATES: tuple[ConversationState, ...] = ("quiz", "on_break")
# The fields of the tutor's reply that a question for a new try needs.
TRY_FIELDS = ("new_try_question", "short_answer", "mastery_criterion")
NOT_MOVE_ON = ("probe", "reteach")


@dataclass(frozen=True)
class LatestQuestionVerdict:
    """A quiz question with its latest verdict, and the judge's reason for that verdict."""

    question: QuizQuestion
    # The question that the answer with the latest verdict answered: the quiz question, or the
    # question of a new try.
    asked: str
    verdict: str | None
    reason: str | None


@dataclass(frozen=True)
class GapConcept:
    """A concept of the quizzed objective, with what code needs for a new try on it."""

    id: int
    name: str
    # "gap", "mastery", or None for a concept that is not checked.
    state: str | None
    tries: int
    questions: list[LatestQuestionVerdict]
    # The newest question of a new try that no verdict counted yet, and its answer if it has one.
    pending: TryQuestion | None
    pending_answer: QuizAnswer | None
    # The second try got a verdict other than move on, so the learner must say what is unclear.
    no_move_on_at_second_try: bool
    # An answer on the concept waits for its verdict: Suro reads it, or its call was lost.
    waiting: bool
    # The conversation can ask a new try: see can_ask_new_tries.
    can_ask: bool

    def counted(self) -> LatestQuestionVerdict | None:
        """The quiz question that the next try counts for: the first one with no move on."""
        return next((q for q in self.questions if q.verdict in NOT_MOVE_ON), None)

    def can_try(self) -> bool:
        """A new try can start on the concept, or its open question can show again.

        Each quiz question of the concept needs a verdict first, so that a try counts for the
        right one.
        """
        return (
            self.can_ask
            and self.state == "gap"
            and self.tries < TRIES
            and all(q.verdict is not None for q in self.questions)
            and self.counted() is not None
            and self.pending_answer is None
        )

    def can_teach_again(self) -> bool:
        """The concept has no try left, and the tutor can teach it again in full."""
        return self.can_ask and self.state == "gap" and self.tries >= TRIES and not self.waiting

    def workable(self) -> bool:
        """The learner can start to work on the concept: a new try, or the full teaching."""
        return self.can_try() or self.can_teach_again()

    def close(self) -> bool:
        """Each latest verdict of the concept with no move on is a probe."""
        return all(q.verdict == "probe" for q in self.questions if q.verdict in NOT_MOVE_ON)


def quiz_over(items: list[QuizItem], answers: list[QuizAnswer], now: datetime) -> bool:
    """Every quiz question has an answer, and Suro reads no answer of the quiz itself.

    An answer of a new try that Suro reads does not hide the results of the quiz.
    """
    return open_item(items, answers) is None and not any(
        a.try_question_id is None and being_read(a, now) for a in answers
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

    An objective with no quiz question has no quiz to wait for.
    """
    if conversation.state == "ended":
        return not await quiz_order(db, conversation.objective_id)
    if conversation.state not in WORK_STATES:
        return False
    return (await quiz_state(db, conversation, now)).next_can_open()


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
    db: AsyncSession, conversation: TutorConversation, answers: list[QuizAnswer]
) -> list[GapConcept]:
    """The concepts of the conversation's objective in order, with their tries.

    The answers are those of the conversation.
    """
    concepts = (
        await db.execute(
            select(Concept.id, Concept.name, MasteryRecord.state, MasteryRecord.tries)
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
            .order_by(TryQuestion.try_number)
        )
    ).all()
    results: dict[int, list[LatestQuestionVerdict]] = {}
    for question, tried, verdict, reason in questions:
        results.setdefault(question.concept_id, []).append(
            LatestQuestionVerdict(question, tried or question.question, verdict, reason)
        )
    # The last one of each concept is its newest.
    newest = {t.concept_id: t for t in try_questions}
    concept_of_try = {t.id: t.concept_id for t in try_questions}
    no_move_on_second = {
        concept_of_try[a.try_question_id]
        for a in answers
        if a.try_question_id is not None and a.try_number == 2 and a.verdict in NOT_MOVE_ON
    }
    concept_of_question = {q.id: q.concept_id for q, *_ in questions}
    waiting = {
        concept_of_question[a.quiz_question_id]
        for a in answers
        if a.verdict is None and a.failure is None
    }
    can_ask = can_ask_new_tries(conversation)
    gaps = []
    for concept_id, name, state, tries in concepts:
        tries = tries or 0
        pending = newest.get(concept_id)
        if pending is not None and pending.try_number <= tries:
            pending = None
        pending_answer = None
        if pending is not None:
            pending_answer = next((a for a in answers if a.try_question_id == pending.id), None)
        gaps.append(
            GapConcept(
                concept_id,
                name,
                state,
                tries,
                results.get(concept_id, []),
                pending,
                pending_answer,
                concept_id in no_move_on_second,
                concept_id in waiting,
                can_ask,
            )
        )
    return gaps


async def concept_in_work(db: AsyncSession, conversation: TutorConversation) -> GapConcept:
    """The concept that the learner works on, in the states that start with "gap_"."""
    gaps = await gap_concepts(db, conversation, await answers_of(db, conversation.id))
    return next(gap for gap in gaps if gap.id == conversation.gap_concept_id)
