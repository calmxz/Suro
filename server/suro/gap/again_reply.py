"""The tutor's reply on a concept after a refusal: see ADR 0026.

Suro teaches a concept that it could not explain, as in the teaching. In place of a question whose
answer Suro could not check, the tutor writes a new one, which counts for the same try. A refused
call leaves the concept unavailable, and the learner can try again at any time.
"""

from typing import LiteralString

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from suro.gap.gap_reply import (
    NEW_QUESTION,
    NEW_TRY_FIELDS,
    failure_with_no_text,
    message_with_question,
    read_history,
    try_question,
)
from suro.gap.gap_rules import Answered, GapConcept, gap_concept
from suro.material.materials import Claim
from suro.models import Concept, TutorConversation
from suro.prompt_text import quoted
from suro.teaching.handoff import History
from suro.tutor import tutor
from suro.tutor.tutor_events import Emit, Failure, TutorEvent
from suro.tutor.tutor_reply import Turn, TutorReplies, assistant

# Words of the two notes below. The scripted tutor of the browser tests reads them.
ASKED_AGAIN = "the learner asks for it again"
NOT_CHECKED = "Suro could not check the answer"


def again_failure(failure: Failure, *, teaches: bool) -> str:
    """Words of a failed reply. The learner sent no text."""
    if failure == "refused":
        act = "explain this concept" if teaches else "ask a new question on this concept"
        return f"Suro cannot {act} now. You can try again later."
    return failure_with_no_text(failure, last=False)


def teach_note(name: str) -> LiteralString:
    return (
        f"Suro could not explain the concept {quoted(name)} before, and {ASKED_AGAIN}. "
        f"Explain {quoted(name)} now, and ask a practice question on it. Explain "
        "no other concept. "
        'Set rating to "none".'
    )


def question_note(name: str, failed: Answered) -> LiteralString:
    # The new question covers the same questions as the one that it replaces: see ADR 0034.
    parts = (
        " It must ask for each part that this question asks for."
        if len(failed.question_ids) > 1
        else ""
    )
    return (
        f"The learner answered this question on the concept {quoted(name)}: "
        f"{quoted(failed.asked)}. {NOT_CHECKED}, and nobody "
        "knows whether it was right. In message, tell the learner in one sentence that Suro could "
        "not check the answer, that this is no fault of theirs, and that a new question comes. Do "
        f"not explain the concept. {NEW_QUESTION} on the same idea, in other words and with "
        f"another example.{parts} {NEW_TRY_FIELDS}"
    )


async def _read(
    replies: TutorReplies, claim: Claim, conversation_id: int, concept_id: int
) -> tuple[TutorConversation, GapConcept, History, LiteralString]:
    async with replies.database.transaction() as db:
        conversation = await db.get_one(TutorConversation, conversation_id)
        history, quotes = await read_history(db, conversation, claim, said=False)
        concept = await gap_concept(db, conversation, concept_id)
    return conversation, concept, history, quotes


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
    note = question_note(concept.name, failed)
    asked = {"role": "user", "content": [tutor.note(note + quotes)]}
    reply, fields = await replies.call(
        claim,
        conversation,
        [*history.messages, asked],
        "tutor",
        emit,
        concept_id=concept_id,
        after_refusal="concept_unavailable",
    )
    shown = message_with_question(fields)

    async def rules(db: AsyncSession, now: TutorConversation) -> None:
        await _available(db, concept_id)
        db.add(
            try_question(
                fields,
                conversation_id=now.id,
                concept_id=concept_id,
                question_ids=failed.question_ids,
                by_assessment=concept.by_assessment,
                try_number=failed.answer.try_number,
                now=replies.outside.clock.now(),
            )
        )
        now.state, now.gap_concept_id = "gap_question", concept_id

    turns = [Turn(asked), Turn(assistant(reply), shown)]
    doubts = fields.doubted_statements
    return await replies.save_reply(claim, conversation.id, history, turns, doubts, rules)
