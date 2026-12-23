"""The judge reads one quiz answer in its own task, while the learner answers the next question.

The claim of a judge call is the answer's judging_started_at, which the request writes in the
transaction of its budget check. A learner who leaves the page does not stop a judge call.
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import exists, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from suro import judge
from suro.database import Database
from suro.ledger import ask
from suro.mastery import record_verdict
from suro.models import Concept, Page, QuizAnswer, QuizQuestion, TryQuestion, TutorConversation
from suro.outside import CALL_TIME_LIMIT, OutsideServices
from suro.saving import Lost, save

log = logging.getLogger(__name__)

# An answer with no verdict and no failure after this time has lost its judge call, such as to
# a server that stopped. The learner can then have it read again.
STUCK_AFTER = timedelta(minutes=25)
assert STUCK_AFTER > CALL_TIME_LIMIT


@dataclass(frozen=True)
class JudgeClaim:
    answer_id: int
    learner_id: int
    material_id: int
    started_at: datetime


def lost_at(answer: QuizAnswer) -> datetime:
    """The time from which an answer with no verdict and no failure lost its judge call."""
    return answer.judging_started_at + STUCK_AFTER


def stuck(answer: QuizAnswer, now: datetime) -> bool:
    return answer.verdict is None and answer.failure is None and now >= lost_at(answer)


def being_read(answer: QuizAnswer, now: datetime) -> bool:
    """A judge call reads the answer now."""
    return answer.verdict is None and answer.failure is None and not stuck(answer, now)


def readable_again(answer: QuizAnswer, now: datetime) -> bool:
    """A read again can read the answer: its judge call broke, or it was lost.

    A refused or cut-off call would fail the same way again, so the learner gets a new question.
    """
    return answer.verdict is None and (answer.failure == "broken" or stuck(answer, now))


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


async def make_unavailable(
    db: AsyncSession, concept_id: int, conversation: TutorConversation | None
) -> None:
    """Suro cannot check the concept now. A learner who works on it goes back to the results."""
    await db.execute(update(Concept).where(Concept.id == concept_id).values(unavailable=True))
    if conversation is not None and conversation.asks_try_on(concept_id):
        conversation.end_gap_work()


async def passage_of(db: AsyncSession, material_id: int, concept: Concept) -> str:
    """The passage of the concept: the text that code reads from its pages."""
    pages = (
        await db.execute(
            select(Page.number, Page.text).where(
                Page.material_id == material_id,
                Page.number.in_(concept.pages),
                Page.unreadable_reason.is_(None),
            )
        )
    ).all()
    return judge.passage([(number, text) for number, text in pages], concept.quote)


class QuizJudges:
    def __init__(self, database: Database, outside: OutsideServices):
        self.database = database
        self.outside = outside
        # The judge calls in progress. A task with no reference can be collected before it ends.
        self.running: set[asyncio.Task[None]] = set()

    def start(self, claim: JudgeClaim) -> None:
        """Starts the judge of one answer. Call it after the transaction of the claim ends."""
        task = asyncio.create_task(self._judge(claim))
        self.running.add(task)
        task.add_done_callback(self.running.discard)

    async def _judge(self, claim: JudgeClaim) -> None:
        result: judge.JudgeReply | judge.JudgeFailure = "broken"
        refused_before = False
        try:
            to_judge, concept_id, refused_before = await self._read(claim)
            reply = await ask(
                self.database,
                self.outside,
                judge.request(to_judge),
                learner_id=claim.learner_id,
                material_id=claim.material_id,
                concept_id=concept_id,
                after_refusal="concept_unavailable" if refused_before else "offered_new_question",
            )
            result = judge.read(reply)
            if result == "broken":
                log.warning("The judge's reply on the answer %d is not valid.", claim.answer_id)
        except Exception:
            log.exception("The judge call on the answer %d failed.", claim.answer_id)
        # A verdict that the database refuses still leaves the answer for a read again. A refused
        # or cut-off call is not broken: a read again would fail the same way.
        saved = await self._save(claim, result, refused_before=refused_before)
        if not saved and isinstance(result, judge.JudgeReply):
            await self._save(claim, "broken", refused_before=refused_before)

    async def _read(self, claim: JudgeClaim) -> tuple[judge.AnswerToJudge, int, bool]:
        """What the judge reads, the concept, and whether it refused an answer of this try before."""
        async with self.database.transaction() as db:
            answer = await db.get_one(QuizAnswer, claim.answer_id)
            # The question of a new try has its own criterion.
            question: QuizQuestion | TryQuestion
            if answer.try_question_id is not None:
                question = await db.get_one(TryQuestion, answer.try_question_id)
            else:
                question = await db.get_one(QuizQuestion, answer.quiz_question_id)
            concept = await db.get_one(Concept, question.concept_id)
            passage = await passage_of(db, claim.material_id, concept)
            refused_before = await db.scalar(
                select(
                    exists().where(
                        QuizAnswer.conversation_id == answer.conversation_id,
                        QuizAnswer.quiz_question_id == answer.quiz_question_id,
                        QuizAnswer.try_number == answer.try_number,
                        QuizAnswer.failure == "refused",
                    )
                )
            )
        to_judge = judge.AnswerToJudge(
            concept=concept.name,
            passage=passage,
            question=question.question,
            criterion=question.mastery_criterion,
            answer=answer.answer,
            try_number=answer.try_number,
        )
        return to_judge, concept.id, bool(refused_before)

    async def _save(
        self,
        claim: JudgeClaim,
        result: judge.JudgeReply | judge.JudgeFailure,
        *,
        refused_before: bool,
    ) -> bool:
        """Saves the verdict and code's record, or the failure, and says whether it could.

        It tries again when the database fails, and it never raises.
        """

        async def write() -> None:
            async with self.database.transaction() as db:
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
                    conversation = await db.get(
                        TutorConversation, conversation_id, with_for_update=True
                    )
                answer = await db.get(QuizAnswer, claim.answer_id, with_for_update=True)
                if answer is None:
                    # The deletion ended while this save waited for its locks.
                    return
                # A commit can succeed and still report a failure, and a later claim can read
                # the answer again. Either way, this call saves nothing more.
                if (
                    answer.verdict is not None
                    or answer.failure is not None
                    or answer.judging_started_at != claim.started_at
                ):
                    return
                question = await db.get_one(QuizQuestion, answer.quiz_question_id)
                if conversation is not None:
                    newest = await db.scalar(
                        select(func.max(TryQuestion.id)).where(
                            TryQuestion.conversation_id == conversation_id,
                            TryQuestion.concept_id == question.concept_id,
                        )
                    )
                    if try_question_id != newest:
                        # The learner left this question, and can be at a newer one on the same
                        # concept. A late verdict must not take them from it.
                        conversation = None
                if isinstance(result, str):
                    answer.failure = result
                    if result == "refused" and refused_before:
                        await make_unavailable(db, question.concept_id, conversation)
                    return
                answer.verdict, answer.reason = result.verdict, result.reason
                # A verdict with no move on and an empty hint must not show the full reason.
                answer.hint = result.hint.strip() or (
                    None if result.verdict == "move_on" else judge.PLAIN_HINT
                )
                answer.judged_at = self.outside.clock.now()
                await record_verdict(db, question, answer.id, result.verdict, answer.try_number)
                if conversation is not None:
                    after_try(conversation, question.concept_id, result.verdict, answer.try_number)

        saved = await save(
            write,
            log,
            retry="Suro could not save the judge's result. It tries again in %d s.",
            lost="Suro could not save the judge's result on the answer %d.",
            lost_args=(claim.answer_id,),
        )
        return not isinstance(saved, Lost)
