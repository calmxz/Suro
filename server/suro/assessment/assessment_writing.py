"""The step that writes the questions of the final assessment on one objective, and shows the first.

It runs in its own task, as a reply of the tutor does: see tutor_reply. A refused call makes its
concepts unavailable, and the learner can try each one again: see ADR 0028.

The question that an answer brings comes from the background, right after the verdict, while the
learner answers the other questions: see ADR 0032.
"""

import logging
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass
from datetime import datetime
from functools import partial

from sqlalchemy import Select, exists, func, select, tuple_, update
from sqlalchemy.ext.asyncio import AsyncSession

from suro.assessment import question_writer
from suro.assessment.assessment_models import Asks, AssessmentAnswer, AssessmentQuestion
from suro.assessment.assessment_rules import Assessment, Slot, assessments_of, go_on
from suro.assessment.question_writer import Missed, Objective, Question, ToWrite
from suro.judge.judging import make_unavailable
from suro.ledger import ask
from suro.material.materials import Claim, budget_used_up
from suro.models import Concept, Material, QuizQuestion, TryQuestion, TutorConversation, TutorTurn
from suro.replies import ReadFailure
from suro.saving import Lost, save
from suro.tutor.tutor_events import Events, Failure, Replied, TurnFailed, TutorEvent
from suro.tutor.tutor_opening import reading_of
from suro.tutor.tutor_queries import objectives_of
from suro.tutor.tutor_reply import TutorReplies

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Needed:
    """What a call needs, of a step or in the background."""

    conversation_id: int
    objective: Objective
    concepts: list[ToWrite]
    # The question that each new one follows, by its concept and what it asks. None: a first one.
    follows: dict[tuple[int, Asks], int | None]
    # The number of the check that the questions are for, by the ID of the concept.
    check_numbers: dict[int, int]
    # The newest question before the call. A later one on the same concept that asks the same is from
    # this call, because no other call writes it meanwhile.
    newest_id: int


def failure_words(failure: Failure) -> str:
    """Words of a failed step. The learner sent no text."""
    if failure == "refused":
        return (
            "Suro cannot write new questions on this now. You can try each idea again in the "
            "concept panel."
        )
    if failure in ("too_long", "no_pages"):
        return "Suro cannot read the pages of this objective at once, so it wrote no questions."
    return "Suro could not write the questions. Try again."


def start(
    replies: TutorReplies, claim: Claim, objective_id: int, concept_id: int | None = None
) -> Events:
    """Writes what the objective needs now, or what one concept needs.

    That concept is unavailable, or it gets a new check.
    """
    return replies.run(
        claim, lambda _: _write(replies, claim, objective_id, concept_id), words=failure_words
    )


@dataclass(frozen=True)
class NextClaim:
    """The claim of a call in the background: the writing_started_at of the answer."""

    # The question whose answer brings the next one.
    question_id: int
    learner_id: int
    material_id: int
    objective_id: int
    started_at: datetime


def _missed(slot: Slot) -> Missed | None:
    probed = slot.probed
    if probed is None or probed.answer is None:
        return None
    question = probed.question
    return Missed(question.question, question.mastery_criterion, probed.answer.reason or "")


def _to_write(slots: Iterable[Slot]) -> list[ToWrite]:
    concepts: dict[int, ToWrite] = {}
    for slot in slots:
        c = slot.concept
        entry = concepts.setdefault(c.id, ToWrite(c.id, c.name, c.kind, c.pages, c.quote, {}))
        entry.asks[slot.asks] = _missed(slot)
    return list(concepts.values())


async def _already(db: AsyncSession, objective_id: int) -> list[str]:
    """Every question on the concepts of the objective, also one that the quiz did not ask."""
    found = []
    for model in (QuizQuestion, TryQuestion, AssessmentQuestion):
        found += await db.scalars(
            select(model.question)
            .join(Concept, Concept.id == model.concept_id)
            .where(Concept.objective_id == objective_id)
            .order_by(model.id)
        )
    return found


async def _told(db: AsyncSession, conversation_id: int) -> list[str]:
    turns = await db.scalars(
        select(TutorTurn.shown)
        .where(
            TutorTurn.conversation_id == conversation_id,
            TutorTurn.role == "assistant",
            TutorTurn.shown.is_not(None),
        )
        .order_by(TutorTurn.position)
    )
    return [shown for shown in turns if shown]


async def _read(
    db: AsyncSession, claim: Claim, objective_id: int, concept_id: int | None, now: datetime
) -> Needed:
    # A lost call in the background can still save its question until this step has the lock.
    await db.scalar(_conversation(claim.material_id, objective_id).with_for_update())
    assessment = (await assessments_of(db, claim.material_id))[objective_id]
    slots = assessment.to_write(now)
    if concept_id is not None:
        of_concept = next(c for c in assessment.concepts if c.concept.id == concept_id)
        slots = [s for s in of_concept.slots or of_concept.new_check() if s.needs_writing(now)]
    for slot in slots:
        # A lost call in the background must not save its question beside the one of this step.
        if slot.last is not None and slot.last.answer is not None:
            slot.last.answer.writing_started_at = None
    return await _needed(db, claim.material_id, objective_id, assessment, slots)


async def _needed(
    db: AsyncSession, material_id: int, objective_id: int, assessment: Assessment, slots: list[Slot]
) -> Needed:
    conversation = (await db.scalars(_conversation(material_id, objective_id))).one()
    material = await db.get_one(Material, material_id)
    objectives = await objectives_of(db, material.id)
    taught = next(e for e in objectives if e.objective.id == objective_id)
    reading = await reading_of(db, material, objectives, taught)
    objective = Objective(
        title=taught.objective.title,
        file_id=conversation.file_id,
        pages_text=reading.pages_text,
        already=await _already(db, objective_id),
        told=await _told(db, conversation.id),
    )
    newest = await db.scalar(select(func.max(AssessmentQuestion.id)))
    numbers = {c.concept.id: c.check_number for c in assessment.concepts}
    follows = {
        (s.concept.id, s.asks): None if s.last is None else s.last.question.id for s in slots
    }
    return Needed(conversation.id, objective, _to_write(slots), follows, numbers, newest or 0)


def _conversation(material_id: int, objective_id: int) -> Select[TutorConversation]:
    """The conversation of the objective. A start that failed can leave another one beside it."""
    return select(TutorConversation).where(
        TutorConversation.material_id == material_id,
        TutorConversation.objective_id == objective_id,
        TutorConversation.state != "not_started",
    )


async def _write(
    replies: TutorReplies, claim: Claim, objective_id: int, concept_id: int | None
) -> TutorEvent:
    async with replies.database.transaction() as db:
        now = replies.outside.clock.now()
        needed = await _read(db, claim, objective_id, concept_id, now)
    conversation_id, objective, concepts = (
        needed.conversation_id,
        needed.objective,
        needed.concepts,
    )
    questions: list[tuple[int, Question]] = []
    # The questions can be there already, such as those of a concept that was unavailable.
    if concepts:
        reply = await ask(
            replies.database,
            replies.outside,
            question_writer.request(objective, concepts),
            learner_id=claim.learner_id,
            material_id=claim.material_id,
            concept_id=concepts[0].concept_id if len(concepts) == 1 else None,
            after_refusal="concept_unavailable",
        )
        result = question_writer.read(reply, objective, concepts)
        if result == "refused":
            await _save(replies, conversation_id, partial(_refused, replies, concepts))
        if isinstance(result, str):
            log.warning("The question writer on the objective %d: %s.", objective_id, result)
            raise TurnFailed(result)
        questions = result
    await _save(
        replies, conversation_id, partial(_written, replies, claim, needed, questions, concept_id)
    )
    return Replied()


async def _save(
    replies: TutorReplies,
    conversation_id: int,
    change: Callable[[AsyncSession, TutorConversation], Awaitable[None]],
) -> None:
    """Runs the change on the locked conversation. It tries again when the database fails."""

    async def write() -> None:
        async with replies.database.transaction() as db:
            await change(
                db, await db.get_one(TutorConversation, conversation_id, with_for_update=True)
            )

    saved = await save(
        write,
        log,
        retry="Suro could not save the new questions. It tries again in %d s.",
        lost="Suro lost the new questions on the conversation %d.",
        lost_args=(conversation_id,),
    )
    if isinstance(saved, Lost):
        raise TurnFailed("broken")


async def _refused(
    replies: TutorReplies,
    concepts: list[ToWrite],
    db: AsyncSession,
    conversation: TutorConversation,
) -> None:
    for concept in concepts:
        await make_unavailable(db, concept.concept_id, None, in_assessment=True)
    # The objective can be over without them.
    if conversation.state == "assessment":
        await go_on(db, conversation, replies.outside.clock.now())


def _row(needed: Needed, id_: int, question: Question, started_at: datetime) -> AssessmentQuestion:
    return AssessmentQuestion(
        concept_id=id_,
        asks=question.asks,
        check_number=needed.check_numbers[id_],
        question=question.question.strip(),
        short_answer=question.short_answer,
        mastery_criterion=question.mastery_criterion,
        created_at=started_at,
        follows_id=needed.follows[id_, question.asks],
    )


async def _written(
    replies: TutorReplies,
    claim: Claim,
    needed: Needed,
    questions: list[tuple[int, Question]],
    concept_id: int | None,
    db: AsyncSession,
    conversation: TutorConversation,
) -> None:
    # A commit can succeed and still report a failure. Then the questions are saved already.
    saved = exists().where(
        AssessmentQuestion.id > needed.newest_id,
        # The background can write the other question on the same concept meanwhile.
        tuple_(AssessmentQuestion.concept_id, AssessmentQuestion.asks).in_(
            [(id_, question.asks) for id_, question in questions]
        ),
    )
    if await db.scalar(select(saved)):
        return
    for id_, question in questions:
        db.add(_row(needed, id_, question, claim.started_at))
        # The IDs give the order of the questions.
        await db.flush()
    if concept_id is not None:
        await db.execute(update(Concept).where(Concept.id == concept_id).values(unavailable=False))
    conversation.state = "assessment"
    await go_on(db, conversation, replies.outside.clock.now(), message_id=claim.message_id)


async def claim_next(
    db: AsyncSession, assessment: Assessment, answer: AssessmentAnswer, now: datetime
) -> None:
    """Claims the call that writes the next question, if the answer brings one.

    The conversation is locked. When the budget is used up, the learner asks for the question later.
    """
    slots = assessment.to_write(now)
    brings = any(s.last is not None and s.last.question.id == answer.question_id for s in slots)
    if brings and not await budget_used_up(db, now):
        answer.writing_started_at = now


async def write_next(replies: TutorReplies, claim: NextClaim) -> None:
    """Writes the question that an answer brings, in the background. It never raises.

    After a failure, the learner can ask for the question: see Assessment.needs_writing.
    """
    needed: Needed | None = None
    result: list[tuple[int, Question]] | ReadFailure = "broken"
    try:
        async with replies.database.transaction() as db:
            assessment = (await assessments_of(db, claim.material_id))[claim.objective_id]
            slot = _slot_after(assessment, claim.question_id)
            if slot is not None:
                needed = await _needed(
                    db, claim.material_id, claim.objective_id, assessment, [slot]
                )
        if needed is not None:
            reply = await ask(
                replies.database,
                replies.outside,
                question_writer.request(needed.objective, needed.concepts),
                learner_id=claim.learner_id,
                material_id=claim.material_id,
                concept_id=needed.concepts[0].concept_id,
                after_refusal="concept_unavailable",
            )
            result = question_writer.read(reply, needed.objective, needed.concepts)
            if isinstance(result, str):
                log.warning(
                    "The next question after the question %d: %s.", claim.question_id, result
                )
    except Exception:
        log.exception("The next question after the question %d failed.", claim.question_id)
    if not await _save_next(replies, claim, needed, result):
        # A question that the database refuses still leaves the button for another one. A failure
        # stays the same one.
        failure = result if isinstance(result, str) else "broken"
        await _save_next(replies, claim, needed, failure)


def _slot_after(assessment: Assessment, question_id: int) -> Slot | None:
    """The slot that waits for a question after this one. None: the answers decided without it."""
    slots = (s for c in assessment.concepts if c.result() is None for s in c.slots)
    after = (s for s in slots if s.last is not None and s.last.question.id == question_id)
    return next((s for s in after if s.wants_question() and s.written is None), None)


async def _save_next(
    replies: TutorReplies,
    claim: NextClaim,
    needed: Needed | None,
    result: list[tuple[int, Question]] | ReadFailure,
) -> bool:
    """Ends the claim, and saves the question if the answers still need it."""

    async def write() -> None:
        async with replies.database.transaction() as db:
            found = _conversation(claim.material_id, claim.objective_id)
            conversation = (await db.scalars(found.with_for_update())).one_or_none()
            answer = await db.get(AssessmentAnswer, claim.question_id, with_for_update=True)
            if conversation is None or answer is None:
                # The learner deleted the session during the call.
                return
            if answer.writing_started_at != claim.started_at:
                # A commit can succeed and still report a failure, or a later step wrote the question.
                return
            answer.writing_started_at = None
            await db.flush()
            assessment = (await assessments_of(db, claim.material_id))[claim.objective_id]
            if needed is None or _slot_after(assessment, claim.question_id) is None:
                return
            if result == "refused":
                await _refused(replies, needed.concepts, db, conversation)
            elif not isinstance(result, str):
                [(id_, question)] = result
                db.add(_row(needed, id_, question, claim.started_at))
                if conversation.state == "assessment":
                    await go_on(db, conversation, replies.outside.clock.now())

    saved = await save(
        write,
        log,
        retry="Suro could not save the next question. It tries again in %d s.",
        lost="Suro lost the next question after the question %d.",
        lost_args=(claim.question_id,),
    )
    return not isinstance(saved, Lost)
