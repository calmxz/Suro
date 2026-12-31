"""The final assessment: the learner starts it, answers its questions, and sees what they showed.

It runs one objective at a time, in the tutor conversation of that objective. Plain code applies
the rules: see assessment_rules and ADR 0028. A new check of one concept runs in the same way: see
ADR 0029.
"""

from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel

from suro.assessment import assessment_writing
from suro.assessment.assessment_judging import AssessmentJudges
from suro.assessment.assessment_models import AssessmentAnswer
from suro.assessment.assessment_rules import assessments_of, complete_sessions, go_on, next_due
from suro.database import Database
from suro.gap.gap_rules import (
    AGAIN_STATES,
    can_open_again,
    conversation_with,
    gap_concept,
    objective_over,
)
from suro.judge.judging import JudgeClaim, claim_again
from suro.material.materials import Claim, Problem, check_budget, claim_step, lock_learner
from suro.outside import OutsideServices
from suro.quiz.quiz import NOTHING_TO_READ, USED_UP
from suro.quiz.quiz_queries import add_turn
from suro.replies import Text
from suro.teaching.next_objective import next_objective
from suro.teaching.teaching import (
    BUSY,
    MessageId,
    StreamedEvent,
    check_text,
    ready_material,
    streamed,
)
from suro.teaching.teaching_view import TeachingView, owned_material, teaching_view
from suro.tutor import tutor
from suro.tutor.tutor_events import Events
from suro.tutor.tutor_queries import conversation_of, has_message
from suro.tutor.tutor_reply import TutorReplies

NOT_YET = "The final assessment starts after the quiz of every objective."
NOTHING_LEFT = "Suro has asked you every question of the final assessment."
STARTED = "Answer the open question of the final assessment first."
NOT_OPEN = "This question has an answer already, or it is not the open question."
NO_CHECK = "Suro cannot check this concept again now."
CLAIM_USED_UP = "It can write new questions again on"


class ConceptToCheck(BaseModel):
    concept_id: int


class AssessmentAnswerBody(BaseModel):
    question_id: int
    text: Text


def add_assessment_routes(
    app: FastAPI, database: Database, outside: OutsideServices, replies: TutorReplies
) -> None:
    judges = AssessmentJudges(database, outside)

    async def view(material_id: int) -> TeachingView:
        return await teaching_view(database, replies, outside.clock, material_id)

    @replies.claiming()
    async def claim_start(material_id: int, message_id: MessageId = None) -> Events:
        now = outside.clock.now()
        async with database.transaction() as db:
            learner, _ = await ready_material(db, material_id)
            if (earlier := await replies.earlier(db, material_id, message_id)) is not None:
                return earlier
            conversation = await conversation_of(db, material_id)
            assessments = await assessments_of(db, material_id)
            if conversation is not None and conversation.state == "assessment":
                objective_id = conversation.objective_id
                if not assessments[objective_id].needs_writing(now):
                    raise HTTPException(409, STARTED)
            else:
                if (
                    conversation is None
                    or not await objective_over(db, conversation, now)
                    or await next_objective(db, material_id) is not None
                ):
                    raise HTTPException(409, NOT_YET)
                due = next_due(assessments)
                if due is None:
                    raise HTTPException(409, NOTHING_LEFT)
                objective_id = due
            await claim_step(db, learner, now, used_up=CLAIM_USED_UP, busy=BUSY)
        # After the transaction: the task of the step must not start inside it.
        return assessment_writing.start(
            replies, Claim(learner.id, material_id, now, message_id), objective_id
        )

    @app.post(
        "/api/materials/{material_id}/assessment/start",
        operation_id="startAssessment",
        responses={status: {"model": Problem} for status in (404, 409, 429, 503)},
    )
    async def start_assessment(
        material_id: int, events: Annotated[Events, Depends(claim_start)]
    ) -> AsyncIterator[StreamedEvent]:
        """Starts the final assessment on the next objective, or writes a question that it needs.

        Streams the end of the step, as newline-delimited JSON.
        """
        async for event in streamed(events, lambda: view(material_id)):
            yield event

    @replies.claiming()
    async def claim_check(
        material_id: int, body: ConceptToCheck, message_id: MessageId = None
    ) -> Events:
        now = outside.clock.now()
        async with database.transaction() as db:
            learner, _ = await ready_material(db, material_id)
            if (earlier := await replies.earlier(db, material_id, message_id)) is not None:
                return earlier
            current = await conversation_of(db, material_id)
            if (
                current is None
                or not await objective_over(db, current, now)
                or not can_open_again(current, over=True)
            ):
                raise HTTPException(409, NO_CHECK)
            conversation = await conversation_with(db, material_id, body.concept_id, AGAIN_STATES)
            if conversation is None:
                raise HTTPException(409, NO_CHECK)
            concept = await gap_concept(db, conversation, body.concept_id)
            complete = material_id in await complete_sessions(db, material_id)
            if not concept.can_check(complete=complete):
                raise HTTPException(409, NO_CHECK)
            await claim_step(db, learner, now, used_up=CLAIM_USED_UP, busy=BUSY)
        # After the transaction: the task of the step must not start inside it.
        return assessment_writing.start(
            replies,
            Claim(learner.id, material_id, now, message_id),
            conversation.objective_id,
            body.concept_id,
        )

    @app.post(
        "/api/materials/{material_id}/assessment/check",
        operation_id="checkAgain",
        responses={status: {"model": Problem} for status in (404, 409, 429, 503)},
    )
    async def check_again(
        material_id: int, events: Annotated[Events, Depends(claim_check)]
    ) -> AsyncIterator[StreamedEvent]:
        """Starts a new check of one concept with new questions.

        Streams the end of the step, as newline-delimited JSON.
        """
        async for event in streamed(events, lambda: view(material_id)):
            yield event

    async def claim_answer(
        material_id: int, body: AssessmentAnswerBody, message_id: UUID | None
    ) -> JudgeClaim | None:
        """Saves the answer with the claim of its judge call. None: it is saved already."""
        now = outside.clock.now()
        async with database.transaction() as db:
            learner = await lock_learner(db)
            material = await owned_material(db, learner, material_id)
            if await has_message(db, material.id, message_id):
                return None
            conversation = await conversation_of(db, material.id, lock=True)
            if conversation is None or conversation.state != "assessment":
                raise HTTPException(409, NOT_OPEN)
            assessments = await assessments_of(db, material.id)
            slot = assessments[conversation.objective_id].open_slot()
            if slot is None or slot.asked[-1].question.id != body.question_id:
                raise HTTPException(409, NOT_OPEN)
            await check_budget(db, now, used_up=USED_UP)
            # The claim of the judge call, in the transaction of the budget check.
            db.add(
                AssessmentAnswer(
                    question_id=body.question_id,
                    answer=body.text,
                    created_at=now,
                    judging_started_at=now,
                )
            )
            await add_turn(
                db,
                conversation.id,
                [tutor.learner_said(body.text)],
                body.text,
                now,
                shown_as="quiz_answer",
                message_id=message_id,
            )
            await go_on(db, conversation, now)
            return JudgeClaim(body.question_id, learner.id, material.id, now)

    @app.post(
        "/api/materials/{material_id}/assessment/answers",
        operation_id="answerAssessment",
        responses={status: {"model": Problem} for status in (400, 404, 409, 413, 429)},
    )
    async def answer_assessment(
        material_id: int, body: AssessmentAnswerBody, message_id: MessageId = None
    ) -> TeachingView:
        """Saves the answer and shows the next question. The judge reads the answer meanwhile."""
        # Before any AI call, and before the database.
        check_text(body.text)
        claim = await claim_answer(material_id, body, message_id)
        # After the transaction: the task of the judge must not start inside it.
        if claim is not None:
            judges.start(claim)
        return await view(material_id)

    @app.post(
        "/api/materials/{material_id}/assessment/read-again",
        operation_id="readAssessmentAgain",
        responses={status: {"model": Problem} for status in (404, 409, 429)},
    )
    async def read_assessment_again(material_id: int) -> TeachingView:
        """The judge reads again each answer whose call broke off or was lost."""
        now = outside.clock.now()
        async with database.transaction() as db:
            learner = await lock_learner(db)
            material = await owned_material(db, learner, material_id)
            await check_budget(db, now, used_up=USED_UP)
            # The save of a judge call locks the conversation too.
            conversation = await conversation_of(db, material.id, lock=True)
            answers: list[AssessmentAnswer] = []
            if conversation is not None and conversation.state == "assessment":
                assessments = await assessments_of(db, material.id)
                answers = assessments[conversation.objective_id].answers
            unread = claim_again(answers, now)
            if not unread:
                raise HTTPException(409, NOTHING_TO_READ)
            claims = [JudgeClaim(a.question_id, learner.id, material.id, now) for a in unread]
        for claim in claims:
            judges.start(claim)
        return await view(material_id)
