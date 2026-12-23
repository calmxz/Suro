"""After a quiz: the learner works on a concept that is not explained yet, or takes a break.

Plain code applies the rules of the tries: see gap_rules. The tutor explains the concept again
and writes the question of each new try, and the judge reads its answer, as in the quiz.
"""

from collections.abc import AsyncIterator
from functools import partial
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from suro import tutor
from suro.database import Database
from suro.gap_reply import explain, failure_with_no_text
from suro.gap_rules import (
    AFTER_QUIZ,
    EXPLAIN_STATES,
    GAP_STATES,
    WORK_STATES,
    can_ask_new_tries,
    concept_in_work,
    gap_concepts,
    objective_over,
    quiz_state,
)
from suro.judging import JudgeClaim, QuizJudges
from suro.materials import Claim, Problem, check_budget, claim_step, lock_learner, step_held
from suro.models import Concept, Learner, Material, TutorConversation
from suro.outside import OutsideServices
from suro.quiz import USED_UP as JUDGE_USED_UP
from suro.quiz_queries import add_turn, save_answer
from suro.replies import Text
from suro.teaching import BUSY, USED_UP, MessageId, StreamedEvent, check_text, streamed
from suro.teaching_view import TeachingView, owned_material, teaching_view
from suro.tutor_events import Events, failure_detail
from suro.tutor_queries import conversation_of, has_message
from suro.tutor_reply import TutorReplies

NOT_OVER = "The quiz of this objective is not over yet."
CHOSEN = "You are on a break already, or you work on a concept now."
NOT_NOW = "Suro can start a new try only after the quiz, and not during another try."
CANNOT_TRY = "This concept cannot get a new try now."
OLD_CONVERSATION = (
    "The teaching of this objective started before Suro gave new tries, so it cannot give one."
)
NOT_WAITING = "Suro is not waiting for what is unclear about a concept now."
NO_SKIP = "Tell Suro what is still unclear. After a second try, this cannot be skipped."
NO_MESSAGE = "Suro now teaches this concept again in full, and takes no message here."
NO_OPEN_QUESTION = "Suro has no open question of a new try."
OTHER_CONCEPT = "You work on another concept now, so Suro did not take this. Write it again there."
OTHER_QUESTION = "This is not the open question any more, so Suro did not take this answer."
NOT_IN_A_TRY = "Suro is not working on a concept with you now."


class GapChoice(BaseModel):
    concept_id: int


class Unclear(BaseModel):
    # The concept that the screen shows. Another tab can have moved the learner to another one.
    concept_id: int
    # None: the learner skips.
    text: Text | None


class GapAnswer(BaseModel):
    # The question of a new try that the screen shows.
    question_id: int
    text: Text


def add_gap_routes(
    app: FastAPI, database: Database, outside: OutsideServices, replies: TutorReplies
) -> None:
    judges = QuizJudges(database, outside)

    async def view(material_id: int) -> TeachingView:
        return await teaching_view(database, replies, outside.clock, material_id)

    async def conversation_on(
        db: AsyncSession, material_id: int, concept_id: int
    ) -> TutorConversation:
        """The conversation on the objective of the concept, locked. Refuses if none started."""
        found = await db.scalar(
            select(TutorConversation)
            .join(Concept, Concept.objective_id == TutorConversation.objective_id)
            .where(
                Concept.id == concept_id,
                TutorConversation.material_id == material_id,
                TutorConversation.state.in_(WORK_STATES),
            )
            .with_for_update(of=TutorConversation)
        )
        if found is None:
            raise HTTPException(409, CANNOT_TRY)
        return found

    async def locked(
        db: AsyncSession, material_id: int, refusal: str
    ) -> tuple[Learner, Material, TutorConversation]:
        """The learner's conversation on the material, locked, in the order of the locks.

        The refusal is the words of the 409 when the material has no conversation.
        """
        learner = await lock_learner(db)
        material = await owned_material(db, learner, material_id)
        conversation = await conversation_of(db, material.id, lock=True)
        if conversation is None:
            raise HTTPException(409, refusal)
        return learner, material, conversation

    @app.post(
        "/api/materials/{material_id}/quiz/break",
        operation_id="takeBreak",
        responses={status: {"model": Problem} for status in (404, 409)},
    )
    async def take_break(material_id: int) -> TeachingView:
        """The learner takes a break after a quiz. To go on, they start the next objective."""
        async with database.transaction() as db:
            _, _, conversation = await locked(db, material_id, NOT_OVER)
            if conversation.state in AFTER_QUIZ:
                raise HTTPException(409, CHOSEN)
            # An objective with no quiz question is over with no quiz, and has no break.
            if conversation.state != "quiz" or not await objective_over(
                db, conversation, outside.clock.now()
            ):
                raise HTTPException(409, NOT_OVER)
            conversation.state = "on_break"
        return await view(material_id)

    @app.post(
        "/api/materials/{material_id}/gap/work",
        operation_id="workOnGap",
        responses={status: {"model": Problem} for status in (404, 409)},
    )
    async def work_on_gap(material_id: int, body: GapChoice) -> TeachingView:
        """The learner works on a concept: Suro asks what is unclear, or shows its open question.

        A concept with no try left gets the tutor's full teaching again. The concept can be of an
        earlier objective: its own conversation then goes on, until the learner leaves the concept.
        """
        now = outside.clock.now()
        async with database.transaction() as db:
            learner, _, conversation = await locked(db, material_id, NOT_OVER)
            # The next objective can be opening now.
            if step_held(learner, now):
                raise HTTPException(409, BUSY)
            # An objective with no quiz question is over in the state "ended".
            if conversation.state not in (*WORK_STATES, "ended"):
                raise HTTPException(409, NOT_NOW)
            if not await objective_over(db, conversation, now):
                raise HTTPException(409, NOT_OVER)
            conversation = await conversation_on(db, material_id, body.concept_id)
            quiz = await quiz_state(db, conversation, now)
            if not quiz.over:
                raise HTTPException(409, NOT_OVER)
            gaps = await gap_concepts(db, conversation, quiz.answers)
            if not can_ask_new_tries(conversation):
                raise HTTPException(409, OLD_CONVERSATION)
            concept = next((gap for gap in gaps if gap.id == body.concept_id), None)
            if concept is None or not concept.workable():
                raise HTTPException(409, CANNOT_TRY)
            conversation.gap_concept_id = concept.id
            conversation.state = "gap_unclear"
            if concept.can_teach_again():
                conversation.state = "gap_last"
            elif concept.pending is not None:
                # The learner left this question with no answer: it shows again, word for word.
                conversation.state = "gap_question"
                question = concept.pending.question
                words = (
                    f"Suro showed the learner again the question of try {concept.pending.try_number} "
                    f'on "{concept.name}", word for word:\n{question}'
                )
                await add_turn(
                    db, conversation.id, [tutor.note(words)], question, now, shown_as="tutor"
                )
        return await view(material_id)

    async def claim_explain(
        material_id: int, body: Unclear, message_id: MessageId = None
    ) -> Events:
        if body.text is not None:
            # Before any AI call, and before the database.
            check_text(body.text)
        now = outside.clock.now()
        async with database.transaction() as db:
            learner, _, conversation = await locked(db, material_id, NOT_WAITING)
            if (earlier := await replies.earlier(db, material_id, message_id)) is not None:
                return earlier
            if conversation.state not in EXPLAIN_STATES:
                raise HTTPException(409, NOT_WAITING)
            if conversation.gap_concept_id != body.concept_id:
                raise HTTPException(409, OTHER_CONCEPT)
            if conversation.state == "gap_last" and body.text is not None:
                raise HTTPException(409, NO_MESSAGE)
            if conversation.state == "gap_unclear" and body.text is None:
                concept = await concept_in_work(db, conversation)
                if concept.no_move_on_at_second_try:
                    raise HTTPException(409, NO_SKIP)
            await claim_step(db, learner, now, used_up=USED_UP, busy=BUSY)
        claim = Claim(learner.id, material_id, now, message_id)
        last = conversation.state == "gap_last"
        words = (
            partial(failure_detail, first=False)
            if body.text is not None
            else partial(failure_with_no_text, last=last)
        )
        # After the transaction: the task of the reply must not start inside it.
        return replies.run(
            claim, lambda emit: explain(replies, claim, body.text, emit), words=words
        )

    @app.post(
        "/api/materials/{material_id}/gap/explain",
        operation_id="explainGap",
        responses={status: {"model": Problem} for status in (400, 404, 409, 413, 429)},
    )
    async def explain_gap(
        material_id: int, events: Annotated[Events, Depends(claim_explain)]
    ) -> AsyncIterator[StreamedEvent]:
        """Streams the tutor's new explanation of the concept, as newline-delimited JSON."""
        async for event in streamed(events, lambda: view(material_id)):
            yield event

    async def claim_answer(
        material_id: int, body: GapAnswer, message_id: UUID | None
    ) -> JudgeClaim | None:
        """Saves the answer with the claim of its judge call. None: it is saved already."""
        now = outside.clock.now()
        async with database.transaction() as db:
            learner, material, conversation = await locked(db, material_id, NO_OPEN_QUESTION)
            if await has_message(db, material.id, message_id):
                return None
            if conversation.state != "gap_question":
                raise HTTPException(409, NO_OPEN_QUESTION)
            concept = await concept_in_work(db, conversation)
            question = concept.pending
            if question is None or concept.pending_answer is not None:
                raise HTTPException(409, NO_OPEN_QUESTION)
            if question.id != body.question_id:
                raise HTTPException(409, OTHER_QUESTION)
            await check_budget(db, now, used_up=JUDGE_USED_UP)
            # The claim of the judge call, in the transaction of the budget check. It counts for
            # the quiz question of the try, so one try has one answer.
            answer, _ = await save_answer(
                db,
                conversation.id,
                question.quiz_question_id,
                question.try_number,
                body.text,
                now,
                message_id=message_id,
                try_question_id=question.id,
            )
            return JudgeClaim(answer.id, learner.id, material.id, now)

    @app.post(
        "/api/materials/{material_id}/gap/answers",
        operation_id="answerGap",
        responses={status: {"model": Problem} for status in (400, 404, 409, 413, 429)},
    )
    async def answer_gap(
        material_id: int, body: GapAnswer, message_id: MessageId = None
    ) -> TeachingView:
        """Saves the answer to the question of the try. The judge reads it meanwhile."""
        # Before any AI call, and before the database.
        check_text(body.text)
        claim = await claim_answer(material_id, body, message_id)
        # After the transaction: the task of the judge must not start inside it.
        if claim is not None:
            judges.start(claim)
        return await view(material_id)

    @app.post(
        "/api/materials/{material_id}/gap/later",
        operation_id="leaveGap",
        responses={status: {"model": Problem} for status in (404, 409)},
    )
    async def leave_gap(material_id: int) -> TeachingView:
        """The learner comes back to the concept later. Its open question waits for that.

        An answer that the judge still reads gets its verdict, which counts the try.
        """
        now = outside.clock.now()
        async with database.transaction() as db:
            learner = await lock_learner(db)
            material = await owned_material(db, learner, material_id)
            # A reply that runs could land on a concept that the learner left.
            if step_held(learner, now):
                raise HTTPException(409, BUSY)
            conversation = await conversation_of(db, material.id, lock=True)
            if conversation is None or conversation.state not in GAP_STATES:
                raise HTTPException(409, NOT_IN_A_TRY)
            conversation.end_gap_work()
        return await view(material_id)
