"""The step that writes the questions of the final assessment on one objective, and shows the first.

It runs in its own task, as a reply of the tutor does: see tutor_reply. A refused call makes its
concepts unavailable, and the learner can try each one again: see ADR 0028.
"""

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from functools import partial

from sqlalchemy import exists, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from suro.assessment import question_writer
from suro.assessment.assessment_models import AssessmentQuestion
from suro.assessment.assessment_rules import Slot, assessments_of, go_on
from suro.assessment.question_writer import Objective, Question, ToWrite
from suro.judge.judging import make_unavailable
from suro.ledger import ask
from suro.material.materials import Claim
from suro.models import Concept, Material, QuizQuestion, TryQuestion, TutorConversation, TutorTurn
from suro.saving import Lost, save
from suro.tutor.tutor_events import Events, Failure, Replied, TurnFailed, TutorEvent
from suro.tutor.tutor_opening import reading_of
from suro.tutor.tutor_queries import objectives_of
from suro.tutor.tutor_reply import TutorReplies

log = logging.getLogger(__name__)

# The questions that one call writes for a new slot: the first one, and one in reserve.
WITH_RESERVE = 2


@dataclass(frozen=True)
class Needed:
    """What the step reads before its call."""

    conversation_id: int
    objective: Objective
    concepts: list[ToWrite]
    # The number of the check that the questions are for, by the ID of the concept.
    check_numbers: dict[int, int]
    # The newest question before the step. A later one on these concepts is from this step, because
    # a learner has one step at a time.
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


def _to_write(slots: list[Slot]) -> list[ToWrite]:
    concepts: dict[int, ToWrite] = {}
    for slot in slots:
        c = slot.concept
        entry = concepts.setdefault(c.id, ToWrite(c.id, c.name, c.kind, c.pages, c.quote, {}))
        entry.counts[slot.asks] = 1 if slot.questions else WITH_RESERVE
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
    db: AsyncSession, claim: Claim, objective_id: int, concept_id: int | None
) -> Needed:
    conversation = await _conversation(db, claim.material_id, objective_id)
    material = await db.get_one(Material, claim.material_id)
    objectives = await objectives_of(db, material.id)
    taught = next(e for e in objectives if e.objective.id == objective_id)
    assessment = (await assessments_of(db, material.id))[objective_id]
    slots = assessment.to_write()
    if concept_id is not None:
        of_concept = next(c for c in assessment.concepts if c.concept.id == concept_id)
        slots = [s for s in of_concept.slots or of_concept.new_check() if s.needs_writing()]
    reading = await reading_of(db, material, objectives, taught)
    objective = Objective(
        title=taught.objective.title,
        file_id=conversation.file_id,
        numbers=reading.numbers,
        pasted_text=material.kind == "text",
        scans=reading.scans,
        already=await _already(db, objective_id),
        told=await _told(db, conversation.id),
    )
    newest = await db.scalar(select(func.max(AssessmentQuestion.id)))
    numbers = {c.concept.id: c.check_number for c in assessment.concepts}
    return Needed(conversation.id, objective, _to_write(slots), numbers, newest or 0)


async def _conversation(db: AsyncSession, material_id: int, objective_id: int) -> TutorConversation:
    return (
        await db.scalars(
            select(TutorConversation).where(
                TutorConversation.material_id == material_id,
                TutorConversation.objective_id == objective_id,
                TutorConversation.state != "not_started",
            )
        )
    ).one()


async def _write(
    replies: TutorReplies, claim: Claim, objective_id: int, concept_id: int | None
) -> TutorEvent:
    async with replies.database.transaction() as db:
        needed = await _read(db, claim, objective_id, concept_id)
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
        AssessmentQuestion.concept_id.in_([id_ for id_, _ in questions]),
    )
    if await db.scalar(select(saved)):
        return
    for id_, question in questions:
        db.add(
            AssessmentQuestion(
                concept_id=id_,
                asks=question.asks,
                check_number=needed.check_numbers[id_],
                question=question.question.strip(),
                short_answer=question.short_answer,
                mastery_criterion=question.mastery_criterion,
                created_at=claim.started_at,
            )
        )
        # The IDs give the order of the questions.
        await db.flush()
    if concept_id is not None:
        await db.execute(update(Concept).where(Concept.id == concept_id).values(unavailable=False))
    conversation.state = "assessment"
    await go_on(db, conversation, replies.outside.clock.now(), message_id=claim.message_id)
