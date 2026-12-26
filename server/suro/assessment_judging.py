"""The judge of the answers of the final assessment. Each verdict can bring the next question."""

from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from suro import judge
from suro.assessment_models import AssessmentAnswer, AssessmentQuestion
from suro.assessment_rules import assessments_of, go_on
from suro.judging import (
    JudgeClaim,
    Judges,
    ToJudge,
    make_unavailable,
    passage_of,
    save_result,
)
from suro.models import Concept, TutorConversation


class AssessmentJudges(Judges):
    async def _read(self, db: AsyncSession, claim: JudgeClaim) -> ToJudge:
        question = await db.get_one(AssessmentQuestion, claim.answer_id)
        answer = await db.get_one(AssessmentAnswer, claim.answer_id)
        concept = await db.get_one(Concept, question.concept_id)
        refused_before = await db.scalar(
            select(
                exists().where(
                    AssessmentAnswer.question_id == AssessmentQuestion.id,
                    AssessmentQuestion.concept_id == question.concept_id,
                    AssessmentQuestion.asks == question.asks,
                    AssessmentAnswer.failure == "refused",
                )
            )
        )
        probes = await db.scalar(
            select(func.count())
            .select_from(AssessmentAnswer)
            .join(AssessmentQuestion)
            .where(
                AssessmentQuestion.concept_id == question.concept_id,
                AssessmentQuestion.asks == question.asks,
                AssessmentAnswer.verdict == "probe",
            )
        )
        to_judge = judge.AnswerToJudge(
            concept=concept.name,
            passage=await passage_of(db, claim.material_id, concept),
            question=question.question,
            criterion=question.mastery_criterion,
            answer=answer.answer,
            # The judge knows only tries. The one more question counts as the second one, so its
            # hint names what is missing.
            try_number=1 + (probes or 0),
        )
        return ToJudge(to_judge, concept.id, bool(refused_before))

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
                select(TutorConversation, Concept.id)
                .join(Concept, Concept.objective_id == TutorConversation.objective_id)
                .join(AssessmentQuestion, AssessmentQuestion.concept_id == Concept.id)
                .where(
                    AssessmentQuestion.id == claim.answer_id,
                    TutorConversation.state != "not_started",
                )
                # It comes first in the order of the locks.
                .with_for_update(of=TutorConversation)
            )
        ).one_or_none()
        if found is None:
            # The learner deleted the session during the call.
            return
        conversation, concept_id = found
        answer = await db.get_one(AssessmentAnswer, claim.answer_id, with_for_update=True)
        now = self.outside.clock.now()
        if not save_result(answer, claim, result, now):
            return
        await db.flush()
        assessment = (await assessments_of(db, claim.material_id))[conversation.objective_id]
        assessed = next(c for c in assessment.concepts if c.concept.id == concept_id)
        concept = assessed.concept
        if assessed.result() == "gap":
            # A reteach decides a procedure at once, also when its other question was refused twice.
            if concept.refused_in_assessment:
                concept.unavailable = False
        elif result == "refused" and refused_before:
            await make_unavailable(db, concept_id, None, in_assessment=True)
        if conversation.state == "assessment":
            await go_on(db, conversation, now)
