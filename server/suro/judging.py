"""The judge reads one quiz answer in its own task, while the learner answers the next question.

The claim of a judge call is the answer's judging_started_at, which the request writes in the
transaction of its budget check. A learner who leaves the page does not stop a judge call.
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select

from suro import judge
from suro.database import Database
from suro.ledger import ask
from suro.mastery import record_verdict
from suro.models import Concept, Page, QuizAnswer, QuizQuestion
from suro.outside import CALL_TIME_LIMIT, OutsideServices

log = logging.getLogger(__name__)

# An answer with no verdict and no failure after this time has lost its judge call, such as to
# a server that stopped. The learner can then have it read again.
STUCK_AFTER = timedelta(minutes=25)
assert STUCK_AFTER > CALL_TIME_LIMIT

# Seconds between the tries to save a verdict, when the database fails.
SAVE_RETRY_WAITS = (1, 2, 4)


@dataclass(frozen=True)
class JudgeClaim:
    answer_id: int
    learner_id: int
    material_id: int
    started_at: datetime


def stuck(answer: QuizAnswer, now: datetime) -> bool:
    return (
        answer.verdict is None
        and answer.failure is None
        and now - answer.judging_started_at >= STUCK_AFTER
    )


def being_read(answer: QuizAnswer, now: datetime) -> bool:
    """A judge call reads the answer now."""
    return answer.verdict is None and answer.failure is None and not stuck(answer, now)


def readable_again(answer: QuizAnswer, now: datetime) -> bool:
    """A read again can read the answer: its judge call broke, or it was lost.

    A refused or cut-off call would fail the same way again. quiz.unread has the same rule in SQL.
    """
    return answer.verdict is None and (answer.failure == "broken" or stuck(answer, now))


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
        try:
            to_judge = await self._read(claim)
            reply = await ask(
                self.database,
                self.outside,
                judge.request(to_judge),
                learner_id=claim.learner_id,
                material_id=claim.material_id,
            )
            result = judge.read(reply)
            if result == "broken":
                log.warning("The judge's reply on the answer %d is not valid.", claim.answer_id)
        except Exception:
            log.exception("The judge call on the answer %d failed.", claim.answer_id)
        # A verdict that the database refuses still leaves the answer for a read again. A refused
        # or cut-off call is not broken: a read again would fail the same way.
        if not await self._save(claim, result) and isinstance(result, judge.JudgeReply):
            await self._save(claim, "broken")

    async def _read(self, claim: JudgeClaim) -> judge.AnswerToJudge:
        async with self.database.transaction() as db:
            answer = await db.get_one(QuizAnswer, claim.answer_id)
            question = await db.get_one(QuizQuestion, answer.quiz_question_id)
            concept = await db.get_one(Concept, question.concept_id)
            pages = (
                await db.execute(
                    select(Page.number, Page.text).where(
                        Page.material_id == claim.material_id,
                        Page.number.in_(concept.pages),
                        Page.unreadable_reason.is_(None),
                    )
                )
            ).all()
        return judge.AnswerToJudge(
            concept=concept.name,
            passage=judge.passage([(number, text) for number, text in pages], concept.quote),
            question=question.question,
            criterion=question.mastery_criterion,
            answer=answer.answer,
            try_number=answer.try_number,
        )

    async def _save(self, claim: JudgeClaim, result: judge.JudgeReply | judge.JudgeFailure) -> bool:
        """Saves the verdict and code's record, or the failure, and says whether it could.

        It tries again when the database fails, and it never raises.
        """

        async def write() -> None:
            async with self.database.transaction() as db:
                answer = await db.get_one(QuizAnswer, claim.answer_id, with_for_update=True)
                # A commit can succeed and still report a failure, and a later claim can read
                # the answer again. Either way, this call saves nothing more.
                if (
                    answer.verdict is not None
                    or answer.failure is not None
                    or answer.judging_started_at != claim.started_at
                ):
                    return
                if isinstance(result, str):
                    answer.failure = result
                    return
                answer.verdict, answer.reason = result.verdict, result.reason
                answer.judged_at = self.outside.clock.now()
                question = await db.get_one(QuizQuestion, answer.quiz_question_id)
                await record_verdict(db, question, answer.id, result.verdict, answer.try_number)

        waits = iter(SAVE_RETRY_WAITS)
        while True:
            try:
                await write()
                return True
            except Exception:
                if (wait := next(waits, None)) is None:
                    log.exception(
                        "Suro could not save the judge's result on the answer %d.", claim.answer_id
                    )
                    return False
                log.warning(
                    "Suro could not save the judge's result. It tries again in %d s.",
                    wait,
                    exc_info=True,
                )
                await asyncio.sleep(wait)
