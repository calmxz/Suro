"""The judge of the answers of a quiz and of the new tries."""

from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from suro.assessment.assessment_rules import assessments_of
from suro.gap.gap_models import TryQuestion
from suro.judge import judge
from suro.judge.judging import (
    JudgeClaim,
    Judges,
    ToJudge,
    make_unavailable,
    passage_of,
    save_result,
)
from suro.judge.mastery import record_new_try, record_verdict
from suro.models import Concept, MasteryRecord, QuizAnswer, QuizQuestion, TutorConversation


def after_try(
    conversation: TutorConversation, concept_id: int, verdict: judge.Verdict, try_number: int
) -> None:
    """Code's move after the verdict on a new try, if the learner still works on its concept."""
    if not conversation.asks_try_on(concept_id):
        return
    # A first try is a new question in place of one of the quiz: its verdict is a result of the quiz.
    if verdict == "move_on" or try_number == 1:
        conversation.end_gap_work()
    elif try_number < judge.TRIES:
        # Suro asks what is unclear, on the same concept.
        conversation.state = "gap_unclear"
    else:
        conversation.state = "gap_last"


async def _assessment_decides(db: AsyncSession, concept_id: int, answer: QuizAnswer) -> bool:
    """The final assessment has the last word on what the answer is about, also while it runs."""
    if answer.quiz_question_id is None:
        # The answer is on a new try after the final assessment.
        return False
    record = await db.get(MasteryRecord, concept_id)
    if record is not None and record.assessed_at is not None:
        return True
    runs = exists().where(
        Concept.id == concept_id,
        TutorConversation.objective_id == Concept.objective_id,
        TutorConversation.state == "assessment",
    )
    return bool(await db.scalar(select(runs)))


class QuizJudges(Judges):
    async def _read(self, db: AsyncSession, claim: JudgeClaim) -> ToJudge:
        answer = await db.get_one(QuizAnswer, claim.answer_id)
        # The question of a new try has its own criterion.
        question: QuizQuestion | TryQuestion
        same_question = QuizAnswer.quiz_question_id == answer.quiz_question_id
        if answer.try_question_id is not None:
            question = await db.get_one(TryQuestion, answer.try_question_id)
            if answer.quiz_question_id is None:
                same_question = QuizAnswer.try_question_id.in_(
                    select(TryQuestion.id).where(
                        TryQuestion.assessment_question_id == question.assessment_question_id
                    )
                )
        else:
            question = await db.get_one(QuizQuestion, answer.quiz_question_id)
        concept = await db.get_one(Concept, question.concept_id)
        refused_before = await db.scalar(
            select(
                exists().where(
                    QuizAnswer.conversation_id == answer.conversation_id,
                    same_question,
                    QuizAnswer.try_number == answer.try_number,
                    QuizAnswer.failure == "refused",
                )
            )
        )
        passage = await passage_of(db, claim.material_id, concept)
        to_judge = judge.AnswerToJudge(
            concept=concept.name,
            passage=passage.text,
            question=question.question,
            criterion=question.mastery_criterion,
            answer=answer.answer,
            try_number=answer.try_number,
        )
        return ToJudge(to_judge, passage, concept.id, bool(refused_before))

    async def _write(
        self,
        db: AsyncSession,
        claim: JudgeClaim,
        result: judge.JudgeReply | judge.JudgeFailure,
        *,
        refused_before: bool,
    ) -> None:
        found = (
            await db.execute(
                select(QuizAnswer.conversation_id, QuizAnswer.try_question_id).where(
                    QuizAnswer.id == claim.answer_id
                )
            )
        ).one_or_none()
        if found is None:
            # The learner deleted the session during the call.
            return
        conversation_id, try_question_id = found
        # The verdict on a new try can move the conversation, which comes first in the
        # order of the locks.
        conversation = None
        if try_question_id is not None:
            conversation = await db.get(TutorConversation, conversation_id, with_for_update=True)
        answer = await db.get(QuizAnswer, claim.answer_id, with_for_update=True)
        if answer is None:
            # The deletion ended while this save waited for its locks.
            return
        question: QuizQuestion | TryQuestion
        # The quiz questions that the verdict is for. Empty for a new try after the final assessment.
        counts_for: list[int]
        if answer.try_question_id is not None:
            question = await db.get_one(TryQuestion, answer.try_question_id)
            counts_for = question.quiz_question_ids
        else:
            question = await db.get_one(QuizQuestion, answer.quiz_question_id)
            counts_for = [question.id]
        concept_id = question.concept_id
        if not save_result(answer, claim, result, self.outside.clock.now()):
            return
        if conversation is not None:
            newest = await db.scalar(
                select(func.max(TryQuestion.id)).where(
                    TryQuestion.conversation_id == conversation_id,
                    TryQuestion.concept_id == concept_id,
                )
            )
            if try_question_id != newest:
                # The learner left this question, and can be at a newer one on the same
                # concept. A late verdict must not take them from it.
                conversation = None
        if isinstance(result, str):
            if (
                result == "refused"
                and refused_before
                and not await _assessment_decides(db, concept_id, answer)
            ):
                await make_unavailable(db, concept_id, conversation)
            return
        if counts_for:
            await record_verdict(
                db, concept_id, counts_for, answer.id, result.verdict, answer.try_number
            )
        else:
            await db.flush()
            assessments = await assessments_of(db, claim.material_id)
            assessed = next(
                c for a in assessments.values() for c in a.concepts if c.concept.id == concept_id
            )
            await record_new_try(db, concept_id, assessed.state(), answer.try_number)
        if conversation is not None:
            after_try(conversation, concept_id, result.verdict, answer.try_number)
