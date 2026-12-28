"""The judge of the answers of the final assessment. Each verdict can bring the next question."""

from datetime import datetime
from functools import partial
from itertools import takewhile

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from suro.assessment.assessment_models import AssessmentAnswer, AssessmentQuestion
from suro.assessment.assessment_rules import assessments_of, go_on
from suro.assessment.assessment_writing import NextClaim, claim_next, write_next
from suro.judge import judge
from suro.judge.judging import (
    JudgeClaim,
    Judges,
    Next,
    ToJudge,
    make_unavailable,
    passage_of,
    save_result,
)
from suro.models import Concept, TutorConversation
from suro.tutor.tutor_reply import TutorReplies


class AssessmentJudges(Judges):
    def __init__(self, replies: TutorReplies):
        super().__init__(replies.database, replies.outside)
        self.replies = replies

    async def _read(self, db: AsyncSession, claim: JudgeClaim) -> ToJudge:
        question = await db.get_one(AssessmentQuestion, claim.answer_id)
        answer = await db.get_one(AssessmentAnswer, claim.answer_id)
        concept = await db.get_one(Concept, question.concept_id)
        assessment = (await assessments_of(db, claim.material_id))[concept.objective_id]
        slots = (slot for c in assessment.concepts for slot in [*c.decided, *c.slots])
        slot = next(s for s in slots if any(q.question.id == question.id for q in s.asked))
        probes = sum(judged.verdict == "probe" for _, judged in slot.judged)
        # The question after a probe is a new try, so a refusal from before the probe does not count.
        answers = [q.answer for q in reversed(slot.asked) if q.answer is not None]
        since_probe = takewhile(lambda judged: judged.verdict != "probe", answers)
        refused_before = any(judged.failure == "refused" for judged in since_probe)
        passage = await passage_of(db, claim.material_id, concept)
        to_judge = judge.AnswerToJudge(
            concept=concept.name,
            passage=passage.text,
            question=question.question,
            criterion=question.mastery_criterion,
            answer=answer.answer,
            # The judge knows only tries. The one more question counts as the second one, so its
            # hint names what is missing.
            try_number=1 + probes,
        )
        return ToJudge(to_judge, passage, concept.id, refused_before)

    async def _write(
        self,
        db: AsyncSession,
        claim: JudgeClaim,
        result: judge.JudgeReply | judge.JudgeFailure,
        *,
        refused_before: bool,
    ) -> Next | None:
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
            return None
        conversation, concept_id = found
        answer = await db.get_one(AssessmentAnswer, claim.answer_id, with_for_update=True)
        now = self.outside.clock.now()
        if save_result(answer, claim, result, now):
            await self._follow(db, conversation, concept_id, answer, now, refused_before)
        elif answer.judging_started_at != claim.started_at:
            return None
        # Also when the save runs again after a commit that reported a failure: the call that the
        # commit claimed did not start then.
        if answer.writing_started_at is None:
            return None
        next_claim = NextClaim(
            answer.question_id,
            claim.learner_id,
            claim.material_id,
            conversation.objective_id,
            answer.writing_started_at,
        )
        return partial(write_next, self.replies, next_claim)

    async def _follow(
        self,
        db: AsyncSession,
        conversation: TutorConversation,
        concept_id: int,
        answer: AssessmentAnswer,
        now: datetime,
        refused_before: bool,
    ) -> None:
        """What a verdict or a failure brings. The answer holds it already."""
        await db.flush()
        assessment = (await assessments_of(db, conversation.material_id))[conversation.objective_id]
        assessed = next(c for c in assessment.concepts if c.concept.id == concept_id)
        concept = assessed.concept
        if assessed.result() == "gap":
            # A reteach decides a procedure at once, also when its other question was refused twice.
            if concept.refused_in_assessment:
                concept.unavailable = False
        elif answer.failure == "refused" and refused_before:
            await make_unavailable(db, concept_id, None, in_assessment=True)
        if conversation.state == "assessment":
            await claim_next(db, assessment, answer, now)
            await go_on(db, conversation, now)
