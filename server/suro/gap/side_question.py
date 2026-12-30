"""The tutor's reply to a side question: the learner asks something before they answer a new try.

The question of the try stays open. The save adds only the two messages: no answer, no verdict, and
no new question, whatever the tutor puts into the fields of its reply. See ADR 0035.
"""

from typing import LiteralString

from sqlalchemy.ext.asyncio import AsyncSession

from suro.gap.gap_models import TryQuestion
from suro.gap.gap_reply import NO_RATING, read_history
from suro.material.materials import Claim
from suro.models import Concept, TutorConversation
from suro.prompt_text import quoted
from suro.tutor import tutor
from suro.tutor.tutor_events import Emit, Failure, TutorEvent
from suro.tutor.tutor_reply import Turn, TutorReplies, assistant

# Words of the note. The scripted tutor of the browser tests reads them.
SIDE_QUESTION = "The learner's message above is a side question"
# "Send" gives an answer here, so no words may tell the learner to send the question again.
ASK_AGAIN = "Ask it again with \u201cAsk Suro first\u201d."


def side_failure(failure: Failure) -> str:
    """Words of a failed reply. The question of the try is still open, and no try is used."""
    if failure == "refused":
        return (
            "Suro cannot reply to this question. Ask it in other words with \u201cAsk Suro "
            "first\u201d, or answer the question of this try."
        )
    if failure == "cut_off":
        # The same question would probably fail in the same way.
        return (
            "Suro's reply grew too long and stopped. Ask for less at once with \u201cAsk Suro "
            "first\u201d."
        )
    if failure == "too_long":
        return (
            "This conversation is too long for Suro to reply. You can still answer the question of "
            "this try."
        )
    return f"Suro's reply broke off. {ASK_AGAIN}"


def side_note(name: str, question: TryQuestion) -> LiteralString:
    """Code's note after a side question. It holds the open question, also for after a pause."""
    return (
        f"{SIDE_QUESTION} on the concept {quoted(name)}, and not an answer. This question of a new "
        f"try is still open, and the learner answers it later: {quoted(question.question)}\n"
        f"What an answer to it must show: {quoted(question.mastery_criterion)}\n"
        "Respond to the side question from the pages that you have. If they do not answer it, say "
        "so.\n"
        "Never give away the answer to the open question, or any part that it asks for. Do not "
        "state it as an explanation, an example, a worked step, a hint, or a translation, and do "
        "not say whether the learner's own idea of the answer is right. This also holds when the "
        "learner asks for it directly, says that they have answered already, or asks for it in "
        "another form. A definition, a rule, a cause, or a condition that the answer needs is a part "
        "of the answer too. Do not repeat it, also when the pages or your earlier messages state it, "
        "and also when the learner asks what a word of the open question means: then explain the "
        "word in general, with nothing from this concept. When a full response would give a part "
        "away, respond only with what does not, say that you cannot give the answer yet, and invite "
        "the learner to try. You can say that your explanation above helps, but do not say what in "
        "it matters.\n"
        "Ask no new question, and do not change the open one. Leave new_try_question, short_answer, "
        f"and mastery_criterion empty. {NO_RATING}"
    )


async def reply_aside(
    replies: TutorReplies, claim: Claim, question_id: int, text: str, emit: Emit
) -> TutorEvent:
    """The tutor's reply to the learner's text, while this question of a new try stays open."""
    async with replies.database.transaction() as db:
        question = await db.get_one(TryQuestion, question_id)
        concept = await db.get_one(Concept, question.concept_id)
        conversation = await db.get_one(TutorConversation, question.conversation_id)
        history, quotes = await read_history(db, conversation, claim, said=True)
    note = tutor.note(side_note(concept.name, question) + quotes)
    asked = {"role": "user", "content": [tutor.learner_said(text), note]}
    reply, fields = await replies.call(
        claim,
        conversation,
        [*history.messages, asked],
        "tutor",
        emit,
        concept_id=concept.id,
        after_refusal="stayed",
    )

    async def rules(_: AsyncSession, __: TutorConversation) -> None:
        """Nothing moves, also when the tutor fills the fields of a new try."""

    turns = [Turn(asked, text), Turn(assistant(reply), fields.message)]
    doubts = fields.doubted_statements
    return await replies.save_reply(claim, conversation.id, history, turns, doubts, rules)
