"""The tutor's reply on a concept after a refusal: see ADR 0026.

Suro teaches a concept that it could not explain, as in the teaching. In place of a question whose
answer Suro could not check, the tutor writes a new one, which counts for the same try. A refused
call leaves the concept unavailable, and the learner can try again at any time.
"""

import json

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from suro import tutor
from suro.gap_reply import NEW_QUESTION, NO_RATING, question_in, read_history
from suro.gap_rules import GapConcept, gap_concepts
from suro.handoff import History
from suro.materials import Claim
from suro.models import Concept, TryQuestion, TutorConversation
from suro.quiz_queries import answers_of
from suro.tutor_events import Emit, Failure, TurnFailed, TutorEvent, failure_detail
from suro.tutor_reply import Turn, TutorReplies, assistant


def again_failure(failure: Failure, *, teaches: bool) -> str:
    """Words of a failed reply. The learner sent no text."""
    if failure == "refused":
        act = "explain this concept" if teaches else "ask a new question on this concept"
        return f"Suro cannot {act} now. You can try again later."
    return failure_detail(failure, first=failure in ("cut_off", "broken"))


def teach_note(name: str) -> str:
    return (
        f'Suro could not explain the concept "{name}" before, and the learner asks for it again. '
        f'Explain "{name}" now, and ask a practice question on it. Explain no other concept. '
        'Set rating to "none".'
    )


def question_note(name: str, asked: str) -> str:
    return (
        f'The learner answered this question on the concept "{name}": '
        f"{json.dumps(asked, ensure_ascii=False)}. Suro could not check the answer, and nobody "
        "knows whether it was right. In message, tell the learner in one sentence that Suro could "
        "not check the answer, that this is no fault of theirs, and that a new question comes. Do "
        f"not explain the concept. {NEW_QUESTION} on the same idea, in other words and with "
        "another example. Put the question in new_try_question and not in message, with its "
        f"short_answer, and a mastery_criterion that states what a full answer must show. {NO_RATING}"
    )


async def _read(
    replies: TutorReplies, claim: Claim, conversation_id: int, concept_id: int
) -> tuple[TutorConversation, GapConcept, History, str]:
    async with replies.database.transaction() as db:
        conversation = await db.get_one(TutorConversation, conversation_id)
        history, quotes = await read_history(db, conversation, claim)
        gaps = await gap_concepts(db, conversation, await answers_of(db, conversation.id))
    return conversation, next(gap for gap in gaps if gap.id == concept_id), history, quotes


async def _available(db: AsyncSession, concept_id: int) -> None:
    """The call passed, so the concept has the state that it had before."""
    await db.execute(update(Concept).where(Concept.id == concept_id).values(unavailable=False))


async def teach_again(
    replies: TutorReplies, claim: Claim, conversation_id: int, concept_id: int, emit: Emit
) -> TutorEvent:
    """Explains a concept that Suro never explained. Its practice question and its quiz follow."""
    conversation, concept, history, quotes = await _read(
        replies, claim, conversation_id, concept_id
    )
    asked = {"role": "user", "content": [tutor.note(teach_note(concept.name) + quotes)]}
    reply, fields = await replies.call(
        claim,
        conversation,
        [*history.messages, asked],
        "tutor",
        emit,
        concept_id=concept_id,
        after_refusal="concept_unavailable",
    )

    async def rules(db: AsyncSession, now: TutorConversation) -> None:
        await _available(db, concept_id)
        now.state, now.gap_concept_id = "teaching", concept_id
        now.practice_open = fields.asks_practice_question

    turns = [Turn(asked), Turn(assistant(reply), fields.message)]
    doubts = fields.doubted_statements
    return await replies.save_reply(claim, conversation.id, history, turns, doubts, rules)


async def ask_again(
    replies: TutorReplies, claim: Claim, conversation_id: int, concept_id: int, emit: Emit
) -> TutorEvent:
    """Asks a new question in place of one whose answer Suro could not check."""
    conversation, concept, history, quotes = await _read(
        replies, claim, conversation_id, concept_id
    )
    failed = concept.failed
    if failed is None:
        raise RuntimeError(f"The concept {concept_id} has no answer that needs a new question.")
    note = question_note(concept.name, failed.asked)
    asked = {"role": "user", "content": [tutor.note(note + quotes)]}
    try:
        reply, fields = await replies.call(
            claim,
            conversation,
            [*history.messages, asked],
            "tutor",
            emit,
            concept_id=concept_id,
            after_refusal="concept_unavailable",
        )
    except TurnFailed as refused:
        if refused.failure == "refused":
            await replies.mark_unavailable(conversation.id, concept_id)
        raise
    question = question_in(fields)

    async def rules(db: AsyncSession, now: TutorConversation) -> None:
        await _available(db, concept_id)
        db.add(
            TryQuestion(
                conversation_id=now.id,
                concept_id=concept_id,
                quiz_question_id=failed.quiz_question_id,
                try_number=failed.try_number,
                question=question,
                short_answer=fields.short_answer,
                mastery_criterion=fields.mastery_criterion,
                created_at=replies.outside.clock.now(),
            )
        )
        now.state, now.gap_concept_id = "gap_question", concept_id

    turns = [Turn(asked), Turn(assistant(reply), f"{fields.message}\n\n{question}")]
    doubts = fields.doubted_statements
    return await replies.save_reply(claim, conversation.id, history, turns, doubts, rules)
