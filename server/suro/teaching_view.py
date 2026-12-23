"""Everything that the screen of the teaching shows: the conversation, the panel, and the quiz.

The learner sees the verdicts of a quiz at its end, so until then nothing that a verdict
changed shows. A verdict on a new try after the quiz hides nothing.
"""

from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, cast
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy import Nullable, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from suro.database import Database
from suro.gap_rules import (
    GAP_STATES,
    NOT_MOVE_ON,
    GapConcept,
    gap_concepts,
    objective_over,
    quizzes_of,
)
from suro.judge import PLAIN_HINT, TRIES, hidden_words, holds_hidden_word, own_words
from suro.judging import being_read, lost_at, passage_of, readable_again
from suro.materials import NO_MATERIAL
from suro.models import (
    Concept,
    Learner,
    MasteryRecord,
    Material,
    Objective,
    QuestionVerdict,
    QuizAnswer,
    QuizQuestion,
    TutorConversation,
    TutorTurn,
)
from suro.next_objective import NextObjective, next_objective
from suro.outside import Clock
from suro.quiz_queries import open_item
from suro.split import QuestionType
from suro.tutor_events import TeachingState
from suro.tutor_queries import conversation_of, speaker
from suro.tutor_reply import TutorReplies

# The web app owns the words: "Explained", "Not yet", "Not asked yet", and "Skipped".
ConceptState = Literal["explained", "not_yet", "not_asked", "skipped"]


class TurnView(BaseModel):
    role: Literal["learner", "tutor"]
    text: str


class PanelConcept(BaseModel):
    id: int
    name: str
    state: ConceptState
    # The quiz questions of the concept whose latest verdict is move on.
    move_ons: int
    question_count: int
    # For not_yet: what the learner reads of the verdict on its first quiz question with a
    # verdict other than move on. The judge's hint, or its reason for an answer with no hint.
    reason: str | None
    # For explained: the date of its latest verdict.
    verdict_date: datetime | None
    # The concept's quiz answers with no verdict that Suro does not read now: the judge call
    # broke, was refused, was cut off, or was lost.
    unchecked_answers: int
    # The tries that a verdict counted: 0 for a concept with no verdict.
    tries: int
    # For not_yet: the learner can start to work on the concept now.
    can_work: bool


class PanelObjective(BaseModel):
    title: str
    # The learner removed it at the review, so its concepts are skipped.
    removed: bool
    # The count of the panel, such as 2 of 5: concepts at mastery.
    explained: int
    concept_count: int
    concepts: list[PanelConcept]


class QuizQuestionView(BaseModel):
    id: int
    concept: str
    # Which question of the concept, from 1.
    number: int
    # The types of the concept's quiz questions, in order.
    types: list[QuestionType]


class Suggestion(BaseModel):
    # None when no concept can get a new try.
    concept_id: int | None
    # "close": each verdict with no move on is a probe. "first": the first concept that can get
    # a new try. "no_tries_left": each concept that is not explained has had its three tries.
    # "cannot_ask": a concept has a try left, and Suro cannot ask a new try on any one now.
    because: Literal["close", "first", "no_tries_left", "cannot_ask"]


class QuizView(BaseModel):
    # The open question, or None when every question has an answer.
    question: QuizQuestionView | None
    # Suro still reads at least one answer, also of an earlier quiz.
    reading: bool
    # While Suro reads, the time from which the learner can ask Suro to read again. None when
    # Suro reads no answer.
    read_again_at: datetime | None
    # The answers that the learner can have read again, also of an earlier quiz.
    unread: int
    # Each concept of the quizzed objective. Empty until the quiz is over.
    results: list[PanelConcept]
    # The concept that Suro suggests to work on. None unless the quiz is over with a concept
    # that is not yet explained.
    suggestion: Suggestion | None


class GapView(BaseModel):
    """The concept of a new try, in the states that start with "gap_"."""

    concept_id: int
    concept: str
    # The try of the next or the open question: 2 or 3. 3 after the last try.
    try_number: int
    # What the learner reads of what was missing, as the panel shows it.
    missing: str | None
    # The learner can skip the question of what is unclear.
    can_skip: bool
    # The open question of the try, in "gap_question" only.
    question_id: int | None
    # The open question has an answer.
    answered: bool
    # Suro reads that answer now. The fields of the quiz cover every other answer too.
    reading: bool
    # While Suro reads that answer, the time from which the learner can ask Suro to read it again.
    read_again_at: datetime | None
    # The learner can have that answer read again.
    can_read_again: bool


class TeachingView(BaseModel):
    state: TeachingState
    # As the learner saw them: no note of code, no thinking, no advisor.
    turns: list[TurnView]
    objectives: list[PanelObjective]
    # Suro is still writing a reply on this material, also after the connection broke.
    writing: bool
    # The words of the last reply on this material if it failed, until the next reply starts.
    failure: str | None
    # The ID of the message that this failure is about. None: the request had no ID.
    failed_message_id: UUID | None
    # The ID of each request that Suro saved, so that the screen can look for a lost one.
    message_ids: list[UUID]
    # None before the quiz of the current objective starts.
    quiz: QuizView | None
    gap: GapView | None
    # The objective that opens when the learner goes on. None before the quiz of the current one is
    # over, and after the last one.
    next: NextObjective | None
    # The learner is after the last objective.
    every_objective_done: bool


async def owned_material(db: AsyncSession, learner: Learner, material_id: int) -> Material:
    material = await db.scalar(
        select(Material).where(Material.id == material_id, Material.learner_id == learner.id)
    )
    if material is None:
        raise HTTPException(404, NO_MATERIAL)
    return material


@dataclass(frozen=True)
class LatestVerdict:
    """The latest verdict of a quiz question with its reason and date, if it has one."""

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


def panel_concept(
    concept_id: int,
    name: str,
    own: set[str],
    state: str | None,
    verdicts: list[LatestVerdict],
    unchecked_answers: int,
    tries: int,
    can_work: bool,
) -> PanelConcept:
    """A concept as the panel shows it, from code's record."""
    checked = state is not None
    mastery = state == "mastery"
    shown = next((v for v in verdicts if v.verdict in NOT_MOVE_ON), None)
    return PanelConcept(
        id=concept_id,
        name=name,
        state="not_asked" if not checked else "explained" if mastery else "not_yet",
        move_ons=sum(v.verdict == "move_on" for v in verdicts) if checked else 0,
        question_count=len(verdicts),
        reason=learner_text(shown.hint, shown.reason, own)
        if shown and checked and not mastery
        else None,
        verdict_date=max((v.judged_at for v in verdicts if v.judged_at), default=None)
        if mastery
        else None,
        unchecked_answers=unchecked_answers,
        tries=tries if checked else 0,
        can_work=can_work,
    )


def suggestion(gaps: list[GapConcept]) -> Suggestion | None:
    """The first concept that can get a new try now, and why. None when no concept is a gap.

    It never names a concept with no try left.
    """
    open_gaps = [gap for gap in gaps if gap.state == "gap"]
    if not open_gaps:
        return None
    first = next((gap for gap in open_gaps if gap.can_try()), None)
    if first is not None:
        return Suggestion(concept_id=first.id, because="close" if first.close() else "first")
    if all(gap.tries >= TRIES for gap in open_gaps):
        return Suggestion(concept_id=None, because="no_tries_left")
    return Suggestion(concept_id=None, because="cannot_ask")


def gap_view(
    conversation: TutorConversation,
    gaps: list[GapConcept],
    missing: dict[int, str | None],
    now: datetime,
) -> GapView | None:
    if conversation.state not in GAP_STATES:
        return None
    concept = next(gap for gap in gaps if gap.id == conversation.gap_concept_id)
    try_number = concept.tries + 1
    if conversation.state == "gap_last":
        try_number = TRIES
    elif concept.pending is not None:
        try_number = concept.pending.try_number
    question = concept.pending if conversation.state == "gap_question" else None
    answer = None if question is None else concept.pending_answer
    reading = answer is not None and being_read(answer, now)
    return GapView(
        concept_id=concept.id,
        concept=concept.name,
        try_number=try_number,
        missing=missing.get(concept.id),
        can_skip=conversation.state == "gap_unclear" and not concept.no_move_on_at_second_try,
        question_id=None if question is None else question.id,
        answered=answer is not None,
        reading=reading,
        read_again_at=lost_at(answer) if answer is not None and reading else None,
        can_read_again=answer is not None and readable_again(answer, now),
    )


async def turns_and_ids(db: AsyncSession, material_id: int) -> tuple[list[TurnView], list[UUID]]:
    """The whole conversation of the learner on the material, in the order in which it ran.

    With it, the IDs of the requests that saved its turns, also of the turns that do not show.

    A gap of an earlier objective adds turns to an earlier tutor conversation, so the time puts
    the tutor conversations together. The turns of one of them stay in their own order.
    """
    time = func.max(TutorTurn.created_at).over(
        partition_by=TutorTurn.conversation_id, order_by=TutorTurn.position
    )
    turns = (
        await db.execute(
            select(TutorTurn.role, TutorTurn.shown, TutorTurn.shown_as, TutorTurn.message_id)
            .join(TutorConversation, TutorConversation.id == TutorTurn.conversation_id)
            .where(TutorConversation.material_id == material_id)
            .order_by(time, TutorTurn.conversation_id, TutorTurn.position)
        )
    ).all()
    shown = [
        TurnView(role=speaker(turn.role, turn.shown_as), text=turn.shown)
        for turn in turns
        if turn.shown is not None
    ]
    return shown, [turn.message_id for turn in turns if turn.message_id is not None]


async def teaching_view(
    database: Database, replies: TutorReplies, clock: Clock, material_id: int
) -> TeachingView:
    # Before the turns. A reply ends after it saved its turns and ended its step. The
    # service runs as one copy, so this process holds every reply: see ADR 0002.
    writing = any(r.claim.material_id == material_id for r in replies.running.values())
    failure = replies.failed.get(material_id)
    now = clock.now()
    # One snapshot: a verdict that commits between two reads moves the state too.
    async with database.transaction(snapshot=True) as db:
        learner = (await db.scalars(select(Learner).where(Learner.spends_owner_budget))).one()
        await owned_material(db, learner, material_id)
        conversation = await conversation_of(db, material_id)
        turns, message_ids = await turns_and_ids(db, material_id)
        quizzes = await quizzes_of(db, material_id, now)
        # The quiz of the current objective, if it started.
        quizzed = next((q for q in quizzes if q.conversation is conversation), None)
        gaps = []
        # The results and the suggestion after the quiz, or the concept of a try.
        if quizzed is not None and (quizzed.over or quizzed.conversation.state in GAP_STATES):
            gaps = await gap_concepts(db, quizzed.conversation, quizzed.answers)
        rows = (
            await db.execute(
                select(
                    Objective,
                    Nullable(Concept.id),
                    Concept.name,
                    MasteryRecord.state,
                    MasteryRecord.tries,
                )
                .outerjoin(Concept, Concept.objective_id == Objective.id)
                .outerjoin(MasteryRecord, MasteryRecord.concept_id == Concept.id)
                .where(Objective.material_id == material_id)
                .order_by(Objective.position, Concept.position)
            )
        ).all()
        # The concepts that the learner can start to work on now, also of an earlier objective.
        workable: set[int] = set()
        following = None
        if quizzed is not None:
            between = quizzed.next_can_open()
        else:
            between = conversation is not None and await objective_over(db, conversation, now)
        if between:
            following = await next_objective(db, material_id)
            with_gap = {objective.id for objective, _, _, record, _ in rows if record == "gap"}
            earlier = [
                gap
                for q in quizzes
                if q.over and q is not quizzed and q.conversation.objective_id in with_gap
                for gap in await gap_concepts(db, q.conversation, q.answers)
            ]
            workable = {gap.id for gap in [*gaps, *earlier] if gap.workable()}
        questions = (
            await db.execute(
                select(
                    QuizQuestion.concept_id,
                    QuestionVerdict.verdict,
                    QuizAnswer.reason,
                    QuizAnswer.hint,
                    QuizAnswer.judged_at,
                )
                .join(Concept, Concept.id == QuizQuestion.concept_id)
                .join(Objective, Objective.id == Concept.objective_id)
                .outerjoin(QuestionVerdict, QuestionVerdict.quiz_question_id == QuizQuestion.id)
                .outerjoin(QuizAnswer, QuizAnswer.id == QuestionVerdict.answer_id)
                .where(Objective.material_id == material_id)
                .order_by(QuizQuestion.concept_id, QuizQuestion.position)
            )
        ).all()
        # A hidden word in a judge's text can be the concept's own word, which the passage holds.
        with_hidden_words = {
            concept_id
            for concept_id, verdict, reason, hint, _ in questions
            if verdict in NOT_MOVE_ON and hidden_words(hint or reason or "")
        }
        own = {
            concept.id: own_words(concept.name, await passage_of(db, material_id, concept))
            for concept in await db.scalars(
                select(Concept).where(Concept.id.in_(with_hidden_words))
            )
        }
    verdicts: dict[int, list[LatestVerdict]] = {}
    for concept_id, verdict, reason, hint, judged_at in questions:
        verdicts.setdefault(concept_id, []).append(LatestVerdict(verdict, reason, hint, judged_at))

    state: TeachingState = "not_started"
    quiz = None
    # An objective whose quiz is not over shows nothing that a verdict changed. An earlier quiz has
    # been over, also while Suro reads one of its answers again.
    hidden = None
    if quizzed is not None and not quizzed.over:
        hidden = quizzed.conversation.objective_id
    # Each answer that Suro does not read now and that has no verdict is unchecked.
    concept_of = {i.question.id: i.question.concept_id for q in quizzes for i in q.items}
    unchecked = Counter(
        concept_of[a.quiz_question_id]
        for q in quizzes
        if q.conversation.objective_id != hidden
        for a in q.answers
        if a.verdict is None and not being_read(a, now)
    )
    if conversation is not None:
        state = conversation.state
    if quizzed is not None:
        item = open_item(quizzed.items, quizzed.answers)
        if quizzed.conversation.state == "quiz":
            state = "quiz" if item is not None else "results"
        every_answer = [a for q in quizzes for a in q.answers]
        read = [a for a in every_answer if being_read(a, now)]
        quiz = QuizView(
            question=None
            if item is None
            else QuizQuestionView(
                id=item.question.id,
                concept=item.concept,
                number=item.number,
                types=cast("list[QuestionType]", item.types),
            ),
            reading=bool(read),
            # The latest one: see ADR 0019.
            read_again_at=max((lost_at(a) for a in read), default=None),
            unread=sum(readable_again(a, now) for a in every_answer),
            results=[],
            suggestion=suggestion(gaps) if quizzed.over else None,
        )

    objectives: dict[int, tuple[Objective, list[PanelConcept]]] = {}
    for objective, concept_id, name, record, tries in rows:
        _, concepts = objectives.setdefault(objective.id, (objective, []))
        if concept_id is not None:
            shown_state = None if objective.id == hidden else record
            shown = panel_concept(
                concept_id,
                name,
                own.get(concept_id, set()),
                shown_state,
                verdicts.get(concept_id, []),
                unchecked[concept_id],
                tries or 0,
                concept_id in workable,
            )
            if objective.removed:
                shown.state = "skipped"
            concepts.append(shown)
    gap = None
    if quiz is not None and quizzed is not None:
        _, results = objectives[quizzed.conversation.objective_id]
        if quizzed.over:
            quiz.results = results
        gap = gap_view(quizzed.conversation, gaps, {c.id: c.reason for c in results}, now)
    return TeachingView(
        state=state,
        turns=turns,
        objectives=[
            PanelObjective(
                title=objective.title,
                removed=objective.removed,
                explained=sum(c.state == "explained" for c in concepts),
                concept_count=len(concepts),
                concepts=concepts,
            )
            for objective, concepts in objectives.values()
        ],
        writing=writing,
        failure=None if failure is None else failure.detail,
        failed_message_id=None if failure is None else failure.message_id,
        message_ids=message_ids,
        quiz=quiz,
        gap=gap,
        next=following,
        every_objective_done=between and following is None,
    )
