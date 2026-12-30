"""After a quiz: the learner works on a concept that is not explained yet, or takes a break.

Plain code applies the rules of the tries: see gap_rules. The tutor explains the concept again
and writes the question of each new try, and the judge reads its answer, as in the quiz.
"""

from collections.abc import AsyncIterator, Sequence
from datetime import datetime
from functools import partial
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from suro.assessment import assessment_writing
from suro.assessment.assessment_rules import assessments_of
from suro.database import Database
from suro.gap.again_reply import again_failure, ask_again, teach_again
from suro.gap.gap_reply import explain, failure_with_no_text
from suro.gap.gap_rules import (
    AFTER_QUIZ,
    AGAIN_STATES,
    EXPLAIN_STATES,
    GAP_STATES,
    LEAVE_STATES,
    can_ask_new_tries,
    can_open_again,
    concept_in_work,
    conversation_with,
    gap_concept,
    gap_concepts,
    objective_over,
    quiz_state,
)
from suro.judge.judging import JudgeClaim
from suro.material.materials import (
    Claim,
    Problem,
    check_budget,
    claim_step,
    lock_learner,
    step_held,
)
from suro.models import (
    Concept,
    ConversationState,
    Learner,
    MasteryRecord,
    Material,
    TutorConversation,
)
from suro.outside import OutsideServices
from suro.prompt_text import digits, quoted
from suro.quiz.quiz import USED_UP as JUDGE_USED_UP
from suro.quiz.quiz_judging import QuizJudges
from suro.quiz.quiz_queries import add_turn, save_answer
from suro.replies import Text
from suro.teaching.teaching import BUSY, USED_UP, MessageId, StreamedEvent, check_text, streamed
from suro.teaching.teaching_reply import leave_for_later, open_its_quiz
from suro.teaching.teaching_view import TeachingView, owned_material, teaching_view
from suro.tutor import tutor
from suro.tutor.tutor_events import Events, failure_detail
from suro.tutor.tutor_queries import conversation_of, has_message
from suro.tutor.tutor_reply import Said, TutorReplies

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
OTHER_CONCEPT = "You work on another concept now, so Suro did not take this."
OTHER_QUESTION = "This is not the open question any more, so Suro did not take this answer."
NOT_IN_A_TRY = "Suro is not working on a concept with you now."
CANNOT_TRY_AGAIN = "Suro cannot try this concept again now."
QUESTION_OPEN = "You can try this concept again after what you work on now."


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
        db: AsyncSession,
        material_id: int,
        concept_id: int,
        states: Sequence[ConversationState],
        refusal: str,
    ) -> TutorConversation:
        """The conversation on the objective of the concept, locked.

        The refusal is the words of the 409 when it is in none of the states.
        """
        found = await conversation_with(db, material_id, concept_id, states)
        if found is None:
            raise HTTPException(409, refusal)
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

    async def work_on(
        db: AsyncSession,
        material_id: int,
        conversation: TutorConversation,
        concept_id: int,
        now: datetime,
    ) -> None:
        """Starts the work on a gap. The conversation is the one that the learner is in."""
        # An objective with no quiz question is over in the state "ended".
        if conversation.state not in AGAIN_STATES:
            raise HTTPException(409, NOT_NOW)
        if not await objective_over(db, conversation, now):
            raise HTTPException(409, NOT_OVER)
        conversation = await conversation_on(db, material_id, concept_id, AGAIN_STATES, CANNOT_TRY)
        quiz = await quiz_state(db, conversation, now)
        if not quiz.over:
            raise HTTPException(409, NOT_OVER)
        assessments = await assessments_of(db, material_id)
        gaps = await gap_concepts(db, conversation, quiz.answers, assessments)
        if not can_ask_new_tries(conversation):
            raise HTTPException(409, OLD_CONVERSATION)
        concept = next((gap for gap in gaps if gap.id == concept_id), None)
        if concept is None or not concept.workable():
            raise HTTPException(409, CANNOT_TRY)
        conversation.gap_concept_id = concept.id
        if concept.pending is not None:
            # The learner left this question with no answer: it shows again, word for word.
            conversation.state = "gap_question"
            question = concept.pending.question
            words = (
                f"Suro showed the learner again the question of try {digits(concept.pending.try_number)} "
                f"on {quoted(concept.name)}, word for word:\n{quoted(question)}"
            )
            await add_turn(
                db, conversation.id, [tutor.note(words)], question, now, shown_as="tutor"
            )
        elif concept.can_teach_again():
            conversation.state = "gap_last"
        else:
            conversation.state = "gap_unclear"

    async def come_back(
        db: AsyncSession,
        material_id: int,
        current: TutorConversation,
        concept_id: int,
        now: datetime,
    ) -> None:
        """Goes on with a concept that the learner left after "Try again": its quiz comes next."""
        if not can_open_again(current, over=await objective_over(db, current, now)):
            raise HTTPException(409, QUESTION_OPEN)
        conversation = await conversation_on(db, material_id, concept_id, AGAIN_STATES, CANNOT_TRY)
        await db.execute(update(Concept).where(Concept.id == concept_id).values(for_later=False))
        conversation.gap_concept_id = concept_id
        await open_its_quiz(db, conversation)

    @app.post(
        "/api/materials/{material_id}/gap/work",
        operation_id="workOnGap",
        responses={status: {"model": Problem} for status in (404, 409)},
    )
    async def work_on_gap(material_id: int, body: GapChoice) -> TeachingView:
        """The learner works on a concept: Suro asks what is unclear, or shows its open question.

        A concept with no try left gets the tutor's full teaching again. The concept can be of an
        earlier objective: its own conversation then goes on, until the learner leaves the concept.
        A concept that the learner left after "Try again" goes on with its quiz questions.
        """
        now = outside.clock.now()
        async with database.transaction() as db:
            learner, _, conversation = await locked(db, material_id, NOT_OVER)
            # The next objective can be opening now.
            if step_held(learner, now):
                raise HTTPException(409, BUSY)
            # The quiz questions of a concept mean nothing after the final assessment decided it.
            its_quiz_waits = (
                select(Concept.for_later)
                .outerjoin(MasteryRecord, MasteryRecord.concept_id == Concept.id)
                .where(Concept.id == body.concept_id, MasteryRecord.assessed_at.is_(None))
            )
            if await db.scalar(its_quiz_waits):
                await come_back(db, material_id, conversation, body.concept_id, now)
            else:
                await work_on(db, material_id, conversation, body.concept_id, now)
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
            claim,
            lambda emit: explain(replies, claim, body.text, emit),
            words=words,
            said=None if body.text is None else Said(body.text, body.concept_id),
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

    async def claim_again(
        material_id: int, body: GapChoice, message_id: MessageId = None
    ) -> Events:
        now = outside.clock.now()
        async with database.transaction() as db:
            learner, _, current = await locked(db, material_id, CANNOT_TRY_AGAIN)
            if (earlier := await replies.earlier(db, material_id, message_id)) is not None:
                return earlier
            conversation = current
            # A new question for the answer that Suro could not check, or a concept from a list.
            if not current.asks_try_on(body.concept_id):
                if not can_open_again(current, over=await objective_over(db, current, now)):
                    raise HTTPException(409, QUESTION_OPEN)
                conversation = await conversation_on(
                    db, material_id, body.concept_id, AGAIN_STATES, CANNOT_TRY_AGAIN
                )
            again = (await gap_concept(db, conversation, body.concept_id)).again()
            if again is None:
                raise HTTPException(409, CANNOT_TRY_AGAIN)
            await claim_step(db, learner, now, used_up=USED_UP, busy=BUSY)
        claim = Claim(learner.id, material_id, now, message_id)
        if again == "assess":
            return assessment_writing.start(
                replies, claim, conversation.objective_id, body.concept_id
            )
        reply = teach_again if again == "teach" else ask_again
        return replies.run(
            claim,
            lambda emit: reply(replies, claim, conversation.id, body.concept_id, emit),
            words=partial(again_failure, teaches=again == "teach"),
        )

    @app.post(
        "/api/materials/{material_id}/gap/again",
        operation_id="tryAgain",
        responses={status: {"model": Problem} for status in (404, 409, 429)},
    )
    async def try_again(
        material_id: int, events: Annotated[Events, Depends(claim_again)]
    ) -> AsyncIterator[StreamedEvent]:
        """Streams the tutor's reply on a concept that a model refused: see ADR 0026.

        It explains a concept that Suro could not explain, or it asks a new question in place of
        one whose answer Suro could not check, also in the final assessment. Newline-delimited JSON.
        """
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
            # The claim of the judge call, in the transaction of the budget check. It keeps the
            # first quiz question of the try, if any, and one question has one answer.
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

        An answer that the judge still reads gets its verdict, which counts the try. After "Try
        again", the quiz questions of the concept wait: see ADR 0026.
        """
        now = outside.clock.now()
        async with database.transaction() as db:
            learner = await lock_learner(db)
            material = await owned_material(db, learner, material_id)
            # A reply that runs could land on a concept that the learner left.
            if step_held(learner, now):
                raise HTTPException(409, BUSY)
            conversation = await conversation_of(db, material.id, lock=True)
            if conversation is None:
                raise HTTPException(409, NOT_IN_A_TRY)
            again = conversation.again_concept_id
            if again is not None and conversation.state in LEAVE_STATES:
                await leave_for_later(db, conversation, again)
            elif conversation.state in GAP_STATES:
                conversation.end_gap_work()
            else:
                raise HTTPException(409, NOT_IN_A_TRY)
        return await view(material_id)
