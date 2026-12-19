"""Everything that the screen of the teaching shows: the conversation, the panel, and the quiz.

The learner sees the verdicts of a quiz at its end, so until then nothing that a verdict
changed shows.
"""

from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, cast

from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from suro.database import Database
from suro.judging import being_read, readable_again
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
    TutorTurn,
)
from suro.outside import Clock
from suro.quiz_queries import answers_of, open_item, quiz_order
from suro.split import QuestionType
from suro.tutor_events import TeachingState
from suro.tutor_queries import conversation_of
from suro.tutor_reply import TutorReplies

# The web app owns the words: "Explained", "Not yet", and "Not asked yet".
ConceptState = Literal["explained", "not_yet", "not_asked"]


class TurnView(BaseModel):
    role: Literal["learner", "tutor"]
    text: str


class PanelConcept(BaseModel):
    name: str
    state: ConceptState
    # The quiz questions of the concept whose latest verdict is move on.
    move_ons: int
    question_count: int
    # For not_yet: the judge's reason on its first quiz question that has a verdict other than
    # move on.
    reason: str | None
    # For explained: the date of its latest verdict.
    verdict_date: datetime | None
    # The concept's quiz answers with no verdict that Suro does not read now: the judge call
    # broke, was refused, was cut off, or was lost.
    unchecked_answers: int


class PanelObjective(BaseModel):
    title: str
    # The count of the panel, such as 2 of 5: concepts at mastery.
    explained: int
    concept_count: int
    concepts: list[PanelConcept]


class QuizQuestionView(BaseModel):
    id: int
    concept: str
    # Which question of the concept, from 1.
    number: int
    # The count of the concept's quiz questions.
    count: int
    # The types of the concept's quiz questions, in order.
    types: list[QuestionType]


class QuizView(BaseModel):
    # The open question, or None when every question has an answer.
    question: QuizQuestionView | None
    # Suro still reads at least one answer.
    reading: bool
    # The answers that the learner can have read again.
    unread: int
    # Each concept of the quizzed objective. Empty until the quiz is over.
    results: list[PanelConcept]


class TeachingView(BaseModel):
    state: TeachingState
    # As the learner saw them: no note of code, no thinking, no advisor.
    turns: list[TurnView]
    objectives: list[PanelObjective]
    # Suro is still writing a reply on this material, also after the connection broke.
    writing: bool
    # The words of the last reply on this material if it failed, until the next reply starts.
    failure: str | None
    # None before the quiz starts.
    quiz: QuizView | None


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
    judged_at: datetime | None


def panel_concept(
    name: str, state: str | None, verdicts: list[LatestVerdict], unchecked_answers: int
) -> PanelConcept:
    """A concept as the panel shows it, from code's record."""
    if state is None:
        return PanelConcept(
            name=name,
            state="not_asked",
            move_ons=0,
            question_count=len(verdicts),
            reason=None,
            verdict_date=None,
            unchecked_answers=unchecked_answers,
        )
    mastery = state == "mastery"
    return PanelConcept(
        name=name,
        state="explained" if mastery else "not_yet",
        move_ons=sum(v.verdict == "move_on" for v in verdicts),
        question_count=len(verdicts),
        reason=None
        if mastery
        else next((v.reason for v in verdicts if v.verdict not in (None, "move_on")), None),
        verdict_date=max((v.judged_at for v in verdicts if v.judged_at), default=None)
        if mastery
        else None,
        unchecked_answers=unchecked_answers,
    )


async def teaching_view(
    database: Database, replies: TutorReplies, clock: Clock, material_id: int
) -> TeachingView:
    # Before the turns. A reply ends after it saved its turns and ended its step. The
    # service runs as one copy, so this process holds every reply: see ADR 0002.
    writing = material_id in replies.running.values()
    failure = replies.failed.get(material_id)
    now = clock.now()
    async with database.transaction() as db:
        learner = (await db.scalars(select(Learner).where(Learner.spends_owner_budget))).one()
        await owned_material(db, learner, material_id)
        conversation = await conversation_of(db, material_id)
        turns, items, answers = [], [], []
        if conversation is not None:
            turns = (
                await db.execute(
                    select(TutorTurn.role, TutorTurn.shown, TutorTurn.shown_as)
                    .where(TutorTurn.conversation_id == conversation.id)
                    .order_by(TutorTurn.position)
                )
            ).all()
            if conversation.state == "quiz":
                items = await quiz_order(db, conversation.objective_id)
                answers = await answers_of(db, conversation.id)
        rows = (
            await db.execute(
                select(Objective.id, Objective.title, Concept.id, Concept.name, MasteryRecord.state)
                .outerjoin(Concept, Concept.objective_id == Objective.id)
                .outerjoin(MasteryRecord, MasteryRecord.concept_id == Concept.id)
                .where(Objective.material_id == material_id)
                .order_by(Objective.position, Concept.position)
            )
        ).all()
        questions = (
            await db.execute(
                select(
                    QuizQuestion.concept_id,
                    QuestionVerdict.verdict,
                    QuizAnswer.reason,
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
    verdicts: dict[int, list[LatestVerdict]] = {}
    for concept_id, verdict, reason, judged_at in questions:
        verdicts.setdefault(concept_id, []).append(LatestVerdict(verdict, reason, judged_at))

    state: TeachingState = "not_started"
    quiz = None
    # The objective whose quiz is not over: it shows nothing that a verdict changed.
    objective_with_hidden_results = None
    unchecked: Counter[int] = Counter()
    if conversation is not None and turns:
        state = cast("TeachingState", conversation.state)
    if conversation is not None and conversation.state == "quiz":
        item = open_item(items, answers)
        reading = any(being_read(a, now) for a in answers)
        state = "quiz" if item is not None else "results"
        over = item is None and not reading
        if over:
            # Suro reads no answer now, so each answer with no verdict is unchecked.
            concept_of = {i.question.id: i.question.concept_id for i in items}
            unchecked.update(concept_of[a.quiz_question_id] for a in answers if a.verdict is None)
        else:
            objective_with_hidden_results = conversation.objective_id
        quiz = QuizView(
            question=None
            if item is None
            else QuizQuestionView(
                id=item.question.id,
                concept=item.concept,
                number=item.number,
                count=item.count,
                types=cast("list[QuestionType]", item.types),
            ),
            reading=reading,
            unread=sum(readable_again(a, now) for a in answers),
            results=[],
        )

    objectives: dict[tuple[int, str], list[PanelConcept]] = {}
    for objective_id, title, concept_id, name, record in rows:
        concepts = objectives.setdefault((objective_id, title), [])
        if concept_id is not None:
            shown_state = None if objective_id == objective_with_hidden_results else record
            concepts.append(
                panel_concept(
                    name, shown_state, verdicts.get(concept_id, []), unchecked[concept_id]
                )
            )
    if quiz is not None and objective_with_hidden_results is None and conversation is not None:
        quiz.results = next(
            concepts
            for (objective_id, _), concepts in objectives.items()
            if objective_id == conversation.objective_id
        )
    return TeachingView(
        state=state,
        turns=[
            TurnView(
                role="tutor" if turn.shown_as == "tutor" or turn.role != "user" else "learner",
                text=turn.shown,
            )
            for turn in turns
            if turn.shown is not None
        ],
        objectives=[
            PanelObjective(
                title=title,
                explained=sum(c.state == "explained" for c in concepts),
                concept_count=len(concepts),
                concepts=concepts,
            )
            for (_, title), concepts in objectives.items()
        ],
        writing=writing,
        failure=failure,
        quiz=quiz,
    )
