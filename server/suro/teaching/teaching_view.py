"""Everything that the screen of the teaching shows: the conversation, the panel, and the quiz.

The learner sees the verdicts of a quiz at its end, so until then nothing that a verdict
changed shows. A verdict on a new try after the quiz hides nothing.
"""

from collections import Counter
from collections.abc import Mapping
from datetime import datetime
from typing import Literal, cast
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from suro.assessment.assessment_rules import Assessment, assessments_of, complete_sessions
from suro.assessment.assessment_view import AssessmentView, assessment_view
from suro.database import Database
from suro.gap.gap_rules import (
    GAP_STATES,
    LEAVE_STATES,
    GapConcept,
    QuizState,
    can_open_again,
    gap_concepts,
    objective_over,
    quizzes_of,
)
from suro.judge.judge import TRIES
from suro.judge.judging import being_read, lost_at, readable_again
from suro.material.material_view import NO_MATERIAL
from suro.material.split import QuestionType
from suro.models import Learner, Material, TutorConversation, TutorTurn
from suro.outside import Clock
from suro.quiz.quiz_queries import open_item
from suro.teaching.late_readings import LateReadings, late_readings_of
from suro.teaching.message_box import can_send_again
from suro.teaching.next_objective import NextObjective, next_objective
from suro.teaching.panel import PanelConcept, PanelObjective, panel_of, panel_rows
from suro.teaching.suggestion import Suggestion, suggestion
from suro.tutor.tutor_events import TeachingState
from suro.tutor.tutor_queries import conversation_of, speaker
from suro.tutor.tutor_reply import TutorReplies


class TurnView(BaseModel):
    role: Literal["learner", "tutor"]
    text: str


class QuizQuestionView(BaseModel):
    id: int
    concept: str
    # Which question of the concept, from 1.
    number: int
    # The types of the concept's quiz questions, in order.
    types: list[QuestionType]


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
    # Each concept of the objective whose quiz or new try got the learner's newest answer. Empty
    # until the current quiz is over, and while Suro reads an answer of the quiz of that objective.
    results: list[PanelConcept]
    # The concept that Suro suggests to work on: one of the results, or else one of the newest
    # objective. None unless the quiz is over with a concept that is not yet explained.
    suggestion: Suggestion | None


class GapView(BaseModel):
    """The concept of a new try, in the states that start with "gap_"."""

    concept_id: int
    concept: str
    # The try of the next or the open question. 1 for a new question in place of one of the quiz, and
    # 3 after the last try.
    try_number: int
    # What the learner reads of what was missing, as the panel shows it.
    missing: str | None
    # As in PanelConcept: what was missing is then about an earlier answer.
    latest_try_right: bool
    # The learner can skip the question of what is unclear.
    can_skip: bool
    # The open question of the try, in "gap_question" only.
    question_id: int | None
    # Its text. After a side question, it is not the tutor's last turn.
    question: str | None
    # The open question has an answer.
    answered: bool
    # Suro reads that answer now. The fields of the quiz cover every other answer too.
    reading: bool
    # While Suro reads that answer, the time from which the learner can ask Suro to read it again.
    read_again_at: datetime | None
    # The learner can have that answer read again.
    can_read_again: bool
    # Suro could not check that answer, and it can ask a new question in its place.
    can_try_again: bool


class TeachingView(BaseModel):
    state: TeachingState
    # As the learner saw them: no note of code, no thinking, no advisor.
    turns: list[TurnView]
    objectives: list[PanelObjective]
    # Suro is still writing a reply on this material, also after the connection broke.
    writing: bool
    # The learner's text that this reply answers, and the ID of its request. None: Suro writes no
    # reply, or the request has no text. Shortly before the reply ends, the turns have it too.
    writing_message: str | None
    writing_message_id: UUID | None
    # The words of the last reply on this material if it failed, until the next reply starts.
    failure: str | None
    # The ID of the message that this failure is about. None: the request had no ID.
    failed_message_id: UUID | None
    # The text of that message, while the learner can send it again in the box that it came from.
    failed_message: str | None
    # The ID of each request that Suro saved, so that the screen can look for a lost one.
    message_ids: list[UUID]
    # None before the quiz of the current objective starts. When that objective is over with no quiz,
    # this is about the earlier answers, and None if there are none.
    quiz: QuizView | None
    gap: GapView | None
    # The concept that Suro explains after "Try again", which the learner can leave for later. None
    # at any other time, also in the quiz on that concept.
    try_again_on: str | None
    # The objective that opens when the learner goes on. None before the quiz of the current one is
    # over, and after the last one.
    next: NextObjective | None
    # The learner is after the last objective.
    every_objective_done: bool
    # The final assessment. None until every objective has had its quiz.
    assessment: AssessmentView | None
    # None: no question on a reading.
    late_readings: LateReadings | None


async def owned_material(db: AsyncSession, learner: Learner, material_id: int) -> Material:
    material = await db.scalar(
        select(Material).where(Material.id == material_id, Material.learner_id == learner.id)
    )
    if material is None:
        raise HTTPException(404, NO_MATERIAL)
    return material


def gap_view(
    conversation: TutorConversation,
    gaps: list[GapConcept],
    panel: PanelObjective,
    now: datetime,
) -> GapView | None:
    if conversation.state not in GAP_STATES:
        return None
    concept = next(gap for gap in gaps if gap.id == conversation.gap_concept_id)
    shown = next(c for c in panel.concepts if c.id == concept.id)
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
        missing=shown.reason,
        latest_try_right=shown.latest_try_right,
        can_skip=conversation.state == "gap_unclear" and not concept.no_move_on_at_second_try,
        question_id=None if question is None else question.id,
        question=None if question is None else question.question,
        answered=answer is not None,
        reading=reading,
        read_again_at=lost_at(answer) if answer is not None and reading else None,
        can_read_again=answer is not None and readable_again(answer, now),
        can_try_again=answer is not None and concept.again() is not None,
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


async def earlier_concepts(
    db: AsyncSession,
    material_id: int,
    quizzes: list[QuizState],
    quizzed: QuizState | None,
    assessments: Mapping[int, Assessment],
) -> list[GapConcept]:
    """The concepts of each other quiz that is over, and of each objective that waits for its quiz.

    An objective of which Suro could explain nothing waits for its quiz too.
    """
    taught = await db.scalars(
        select(TutorConversation)
        .where(TutorConversation.material_id == material_id, TutorConversation.state == "ended")
        .order_by(TutorConversation.id)
    )
    works = [(q.conversation, q.answers) for q in quizzes if q.over and q is not quizzed]
    works += [(conversation, []) for conversation in taught]
    return [gap for c, answers in works for gap in await gap_concepts(db, c, answers, assessments)]


async def teaching_view(
    database: Database, replies: TutorReplies, clock: Clock, material_id: int
) -> TeachingView:
    # Before the turns. A reply ends after it saved its turns and ended its step. The
    # service runs as one copy, so this process holds every reply: see ADR 0002.
    writing = replies.running_on(material_id)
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
        assessments = await assessments_of(db, material_id)
        gaps = []
        # The suggestion after the quiz, or the concept of a try.
        if quizzed is not None and (quizzed.over or quizzed.conversation.state in GAP_STATES):
            gaps = await gap_concepts(db, quizzed.conversation, quizzed.answers, assessments)
        rows = await panel_rows(db, material_id, assessments)
        late_readings = await late_readings_of(db, material_id)
        following = None
        if quizzed is not None:
            between = quizzed.next_can_open()
        else:
            between = conversation is not None and await objective_over(db, conversation, now)
        if between:
            following = await next_objective(db, material_id)
        every_objective_done = between and following is None
        complete = None
        if conversation is not None and (
            every_objective_done or conversation.state == "assessment"
        ):
            complete = material_id in await complete_sessions(db, material_id)
        # The concepts that the learner can start now, also of an earlier objective.
        workable: set[int] = set()
        again: set[int] = set()
        checkable: set[int] = set()
        known = gaps
        if conversation is not None and can_open_again(conversation, over=between):
            earlier = await earlier_concepts(db, material_id, quizzes, quizzed, assessments)
            known = [*gaps, *earlier]
            again = {gap.id for gap in known if gap.again()}
            if between:
                checkable = {gap.id for gap in known if gap.can_check(complete=bool(complete))}
            workable = {
                gap.id
                for gap in known
                if (gap.for_later and not gap.by_assessment) or (between and gap.workable())
            }

    state: TeachingState = "not_started"
    quiz = None
    # An answer on a new try after the final assessment has no quiz question.
    concept_of: dict[int | None, int] = {
        i.question.id: i.question.concept_id for q in quizzes for i in q.items
    }
    # After the final assessment decided a concept, only the new tries for its questions count. The
    # route of "read again" follows the same rule, and so does the end of a quiz: see lock_answers and
    # quiz_over.
    decided = [c for a in assessments.values() for c in a.concepts if c.decided]
    decided_ids = {c.concept.id for c in decided}
    counting = [
        a
        for q in quizzes
        for a in q.answers
        if concept_of.get(a.quiz_question_id) not in decided_ids
    ]
    # The quiz after "Try again" asks about one concept, also of an earlier objective. Only that
    # concept hides until Suro has read its last answer.
    hidden = {
        concept_of[a.quiz_question_id] for a in counting if a.after_results and being_read(a, now)
    }
    # Any other quiz that is not over hides everything that a verdict changed in its objective.
    if quizzed is not None and not quizzed.over:
        tried = quizzed.conversation.again_concept_id
        hidden |= {i.question.concept_id for i in quizzed.items} if tried is None else {tried}
    # A quiz question is unchecked while its newest answer has no verdict and Suro does not read it.
    newest = {a.quiz_question_id: a for a in counting if a.quiz_question_id is not None}
    unchecked = Counter(
        concept_of[a.quiz_question_id]
        for a in newest.values()
        if a.verdict is None
        and not being_read(a, now)
        and concept_of[a.quiz_question_id] not in hidden
    )
    for c in decided:
        unchecked[c.concept.id] = c.unchecked(now)
    # The newest answer on each concept, by the order of the answers. The judge can read two of them
    # at once, so the times of the verdicts do not tell. After the final assessment decided a concept,
    # only the answers of its new tries are here.
    newest_on = {
        concept_of[a.quiz_question_id]: a for a in counting if a.quiz_question_id is not None
    }
    for c in decided:
        of_tries = [t.answer for t in c.tries if t.answer is not None]
        if of_tries:
            newest_on[c.concept.id] = max(of_tries, key=lambda a: a.id)
    right_tries = {
        concept_id
        for concept_id, a in newest_on.items()
        if a.try_question_id is not None and a.verdict == "move_on"
    }
    # The concepts that wait for a result in the objective in work. During a new check, that is its
    # concept, and any concept that the final assessment did not decide yet: the same run asks it.
    asked_now: set[int] = set()
    if conversation is not None and conversation.state == "assessment":
        in_work = assessments[conversation.objective_id].concepts
        asked_now = {c.concept.id for c in in_work if c.slots}
    panel = panel_of(
        rows,
        hidden=hidden,
        asked_now=asked_now,
        unchecked=unchecked,
        workable=workable,
        again=again,
        checkable=checkable,
        right_tries=right_tries,
        decided=decided_ids,
    )
    if conversation is not None:
        state = conversation.state
    # The newest answer, with its quiz. An answer on a hidden concept does not count yet: its quiz
    # still runs. The results before the final assessment and after it follow the same answer.
    newest_answered = max(
        (
            (a, q)
            for q in quizzes
            for a in q.answers
            if concept_of.get(a.quiz_question_id) not in hidden
        ),
        key=lambda pair: pair[0].id,
        default=None,
    )
    results_quiz = quizzed if newest_answered is None else newest_answered[1]
    # An objective with no quiz question has no quiz of its own.
    over = between if quizzed is None else quizzed.over
    if quizzed is not None or (over and any(q.answers for q in quizzes)):
        results = []
        if over and results_quiz is not None and results_quiz.over:
            results = panel[results_quiz.conversation.objective_id].concepts
        ids = {c.id for c in results}
        item = None if quizzed is None else open_item(quizzed.items, quizzed.answers)
        if state == "quiz":
            state = "quiz" if item is not None else "results"
        read = [a for a in counting if being_read(a, now)]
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
            unread=sum(readable_again(a, now) for a in counting),
            results=results,
            suggestion=suggestion([g for g in known if g.id in ids], gaps) if over else None,
        )

    try_again_on = None
    if conversation is not None and conversation.state in LEAVE_STATES:
        try_again_on = next(
            (
                c.name
                for o in panel.values()
                for c in o.concepts
                if c.id == conversation.gap_concept_id
            ),
            None,
        )
    gap = None
    if quizzed is not None:
        objective = panel[quizzed.conversation.objective_id]
        gap = gap_view(quizzed.conversation, gaps, objective, now)
    assessment = None
    if conversation is not None and complete is not None:
        last_quizzed = None
        if newest_answered is not None:
            answer, answered_quiz = newest_answered
            last_quizzed = (answer.created_at, answered_quiz.conversation.objective_id)
        assessment = assessment_view(
            conversation, assessments, panel, now, last_quizzed=last_quizzed, complete=complete
        )
    return TeachingView(
        state=state,
        turns=turns,
        objectives=list(panel.values()),
        writing=writing is not None,
        writing_message=None if writing is None or writing.said is None else writing.said.text,
        writing_message_id=None
        if writing is None or writing.said is None
        else writing.claim.message_id,
        failure=None if failure is None else failure.detail,
        failed_message_id=None if failure is None else failure.message_id,
        failed_message=failure.said.text
        if failure is not None
        and failure.said is not None
        and can_send_again(
            conversation, failure.said, None if gap is None or gap.answered else gap.question_id
        )
        else None,
        message_ids=message_ids,
        quiz=quiz,
        gap=gap,
        try_again_on=try_again_on,
        next=following,
        every_objective_done=every_objective_done,
        assessment=assessment,
        late_readings=late_readings,
    )
