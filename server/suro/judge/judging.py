"""The judge reads one answer in its own task, while the learner answers the next question.

The claim of a judge call is the answer's judging_started_at, which the request writes in the
transaction of its budget check. A learner who leaves the page does not stop a judge call.
"""

import asyncio
import logging
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from suro.assessment.assessment_models import AssessmentAnswer
from suro.database import Database
from suro.judge import judge
from suro.ledger import ask
from suro.material.page_images import page_images
from suro.models import Concept, Material, Page, QuizAnswer, TutorConversation
from suro.outside import CALL_TIME_LIMIT, OutsideServices
from suro.saving import Lost, save

log = logging.getLogger(__name__)

# An answer with no verdict and no failure after this time has lost its judge call, such as to
# a server that stopped. The learner can then have it read again.
STUCK_AFTER = timedelta(minutes=25)
assert STUCK_AFTER > CALL_TIME_LIMIT

# The failures of a judge call that would come again for the same answer, so the learner gets a new
# question: see ADR 0026. A broken call can be read again.
NEW_QUESTION_AFTER = ("refused", "cut_off")

# Work that a saved result brings, such as the next question. Its claim is saved with the result, and
# it starts right after the transaction. It never raises.
type Next = Callable[[], Awaitable[None]]

# An answer that the judge reads.
type JudgedAnswer = QuizAnswer | AssessmentAnswer


@dataclass(frozen=True)
class JudgeClaim:
    # The ID of a quiz answer, or of the question in the final assessment.
    answer_id: int
    learner_id: int
    material_id: int
    started_at: datetime


def lost_at(answer: JudgedAnswer) -> datetime:
    """The time from which an answer with no verdict and no failure lost its judge call."""
    return answer.judging_started_at + STUCK_AFTER


def stuck(answer: JudgedAnswer, now: datetime) -> bool:
    return answer.verdict is None and answer.failure is None and now >= lost_at(answer)


def being_read(answer: JudgedAnswer, now: datetime) -> bool:
    """A judge call reads the answer now."""
    return answer.verdict is None and answer.failure is None and not stuck(answer, now)


def readable_again(answer: JudgedAnswer, now: datetime) -> bool:
    """A read again can read the answer: its judge call broke, or it was lost.

    A refused or cut-off call would fail the same way again, so the learner gets a new question.
    """
    return answer.verdict is None and (answer.failure == "broken" or stuck(answer, now))


def claim_again[A: JudgedAnswer](answers: Iterable[A], now: datetime) -> list[A]:
    """Claims a new judge call for each answer that can be read again, and returns those answers.

    The caller locks the answers and checks the budget, in the same transaction.
    """
    claimed = [answer for answer in answers if readable_again(answer, now)]
    for answer in claimed:
        answer.failure, answer.judging_started_at = None, now
    return claimed


def waits_for_verdict(answer: JudgedAnswer) -> bool:
    """The answer can still get a verdict: the judge reads it, or can read it again."""
    return answer.verdict is None and answer.failure in (None, "broken")


def save_result(
    answer: JudgedAnswer,
    claim: JudgeClaim,
    result: judge.JudgeReply | judge.JudgeFailure,
    now: datetime,
) -> bool:
    """Writes the verdict or the failure on the answer, and says whether this call wrote it.

    A commit can succeed and still report a failure, and a later claim can read the answer again.
    Either way, this call saves nothing more.
    """
    if (
        answer.verdict is not None
        or answer.failure is not None
        or answer.judging_started_at != claim.started_at
    ):
        return False
    if isinstance(result, str):
        answer.failure = result
        return True
    answer.verdict, answer.reason = result.verdict, result.reason
    # A verdict with no move on and an empty hint must not show the full reason.
    answer.hint = result.hint.strip() or (None if result.verdict == "move_on" else judge.PLAIN_HINT)
    answer.judged_at = now
    return True


async def make_unavailable(
    db: AsyncSession,
    concept_id: int,
    conversation: TutorConversation | None,
    *,
    in_assessment: bool = False,
) -> None:
    """Suro cannot check the concept now. A learner who works on it goes back to the results."""
    await db.execute(
        update(Concept)
        .where(Concept.id == concept_id)
        .values(unavailable=True, refused_in_assessment=in_assessment)
    )
    if conversation is not None and conversation.asks_try_on(concept_id):
        conversation.end_gap_work()


@dataclass(frozen=True)
class Passage:
    """What the judge reads of the material for one concept."""

    text: str
    ocr_text: str
    # The pages with no text of their own, which the judge gets as images.
    image_pages: list[int]


async def passage_of(db: AsyncSession, material_id: int, concept: Concept) -> Passage:
    pages = (
        await db.execute(
            select(Page.number, Page.text, Page.read_from).where(
                Page.material_id == material_id,
                Page.number.in_(concept.pages),
                Page.unreadable_reason.is_(None),
            )
        )
    ).all()
    texts = [(n, text if by == "text" else judge.SEE_IMAGE) for n, text, by in pages]
    return Passage(
        judge.passage(texts, concept.quote),
        "\n".join(text for _, text, by in pages if by != "text"),
        sorted(n for n, _, by in pages if by != "text"),
    )


@dataclass(frozen=True)
class ToJudge:
    # Without the images and the OCR text of the passage, which the call adds.
    answer: judge.AnswerToJudge
    passage: Passage
    concept_id: int
    # The judge refused an earlier answer to the same question, or to one in its place.
    refused_before: bool


class Judges(ABC):
    """Runs the judge calls on one kind of answer."""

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
        saved = await self._judge_and_save(claim)
        if saved is not None and not isinstance(saved, Lost):
            await saved()

    async def _judge_and_save(self, claim: JudgeClaim) -> Next | Lost | None:
        """It ends before the work that follows, so that the page images do not stay in memory."""
        result: judge.JudgeReply | judge.JudgeFailure = "broken"
        refused_before = False
        try:
            async with self.database.transaction() as db:
                found = await self._read(db, claim)
            refused_before = found.refused_before
            images = await self._images(claim.material_id, found.passage.image_pages)
            answer = replace(found.answer, ocr_text=found.passage.ocr_text, images=images)
            reply = await ask(
                self.database,
                self.outside,
                judge.request(answer),
                learner_id=claim.learner_id,
                material_id=claim.material_id,
                concept_id=found.concept_id,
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
        if isinstance(saved, Lost) and isinstance(result, judge.JudgeReply):
            saved = await self._save(claim, "broken", refused_before=refused_before)
        return saved

    async def _images(self, material_id: int, numbers: list[int]) -> tuple[tuple[int, bytes], ...]:
        """The pages as images, from Suro's own copy."""
        if not numbers:
            return ()
        async with self.database.transaction() as db:
            path = (await db.get_one(Material, material_id)).copy_path
        if path is None:
            raise RuntimeError(f"The material {material_id} has no own copy.")
        images = await page_images(await self.outside.storage.load(path), numbers)
        return tuple(zip(numbers, images, strict=True))

    @abstractmethod
    async def _read(self, db: AsyncSession, claim: JudgeClaim) -> ToJudge:
        """What the judge reads."""

    @abstractmethod
    async def _write(
        self,
        db: AsyncSession,
        claim: JudgeClaim,
        result: judge.JudgeReply | judge.JudgeFailure,
        *,
        refused_before: bool,
    ) -> Next | None:
        """Saves the verdict and what follows from it, or the failure. It can run again.

        It returns the work that comes after the save, if any.
        """

    async def _save(
        self,
        claim: JudgeClaim,
        result: judge.JudgeReply | judge.JudgeFailure,
        *,
        refused_before: bool,
    ) -> Next | Lost | None:
        """Saves the result, and returns the work that comes after it, if any.

        It tries again when the database fails, and it never raises.
        """

        async def write() -> Next | None:
            async with self.database.transaction() as db:
                return await self._write(db, claim, result, refused_before=refused_before)

        return await save(
            write,
            log,
            retry="Suro could not save the judge's result. It tries again in %d s.",
            lost="Suro could not save the judge's result on the answer %d.",
            lost_args=(claim.answer_id,),
        )
