"""The tutor's reply on a gap: the concept again, and a question for a new try.

The reply runs in its own task, as each tutor reply does: see tutor_reply. Code's record of the
teaching does not move. The save adds the question of the try, or ends the work on the concept
after the last try, in the transaction of the turns.
"""

from collections.abc import Sequence
from datetime import datetime
from typing import LiteralString

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from suro.gap.gap_models import TryQuestion
from suro.gap.gap_rules import GapConcept, concept_in_work, earlier_questions
from suro.judge.judge import TRIES
from suro.material.materials import Claim
from suro.material.split import CRITERION_RULE
from suro.models import TutorConversation
from suro.prompt_text import digits, quoted
from suro.teaching.handoff import History, history_of
from suro.tutor import tutor
from suro.tutor.tutor_events import Emit, Failure, TurnFailed, TutorEvent, failure_detail
from suro.tutor.tutor_opening import language_quotes
from suro.tutor.tutor_queries import conversation_of
from suro.tutor.tutor_reply import Rules, Turn, TutorReplies, assistant

# The fields of the tutor's reply stay as they are. A rating means nothing here.
NO_RATING = 'Set rating to "none" and asks_practice_question to false.'
# The words of a note that asks for the question of a new try, and of the note after the last
# try. The scripted tutor of the browser tests reads them.
NEW_QUESTION = "Then write one new question"
ASKS_NO_QUESTION = "Ask no question"
# A learner can copy the answer to an earlier question with the same case.
ANOTHER_CASE = (
    "Use a different kind of case than the earlier questions on the concept, when the material "
    "allows it."
)
OTHER_QUESTIONS = (
    "The other earlier questions on the concept. They are here only so that you use a different "
    "kind of case, and they never add a part to the new question:"
)
# With the rule on the language alone, 4 of 7 questions left out an open part: see ADR 0021.
STILL_ASKS_ALL = (
    "The new question still asks for every part that is open, also one that the learner's message "
    "already gives."
)
# The rule on the language in the tutor's instructions does not name this question: see ADR 0021.
QUESTION_LANGUAGE = (
    "Write the new question in the language of your message, also when the earlier questions are in "
    "another language."
)
# The language of that question, and how to fill the fields of the reply for it.
NEW_TRY_FIELDS = (
    f"{QUESTION_LANGUAGE} "
    "Put the question in new_try_question and not in message, with its short_answer, and a "
    f"mastery_criterion. For the mastery_criterion, {CRITERION_RULE} {NO_RATING}"
)

# Before the quotes for the learner's language, which call themselves the latest texts.
MESSAGE_IS_NEWER = " The learner's message above is newer than the texts below."

# For a concept with more than one open question.
EACH_PART = (
    "One new question covers every part that is still open, and a right answer to it closes all of "
    "them. So it must openly ask for each missing part, and it must not state any of them. Where "
    "the latest verdict is probe, ask only for what the reason says is missing. Where it is "
    "reteach, ask for the whole of what that question asked. For a procedure or a calculation, the "
    "one question can ask the learner to work it out and to say why."
)


def failure_with_no_text(failure: Failure, *, last: bool) -> str:
    """Words of a failed reply on a skip, or after the last try: the learner sent no text."""
    if failure == "refused":
        # The same request would be refused again.
        if last:
            return "Suro cannot teach this concept again now. Come back to it later."
        return "Suro cannot reply to this. Write what is unclear to you instead."
    # Only these two invite another try. The others have to do with the whole conversation.
    return failure_detail(failure, first=failure in ("cut_off", "broken"))


def _verdicts(concept: GapConcept) -> LiteralString:
    """The questions whose latest answer did not show the idea, each with the judge's full reason."""
    lines = (
        f"- Question: {quoted(a.asked)}. Latest verdict: "
        # The verdict is one of these two: see not_shown.
        f"{'probe' if a.verdict == 'probe' else 'reteach'}. "
        f"The judge's reason: {quoted(a.reason or '')}"
        for a in concept.not_shown
    )
    # One answer to a new try can be the latest one of two questions.
    return "\n".join(dict.fromkeys(lines))


def _others(concept: GapConcept, earlier: Sequence[str]) -> LiteralString:
    """The earlier questions that are not among the open ones of the note."""
    open_ones = {a.asked for a in concept.not_shown}
    lines: list[LiteralString] = [
        f"- {quoted(q)}\n" for q in dict.fromkeys(earlier) if q not in open_ones
    ]
    return f"{OTHER_QUESTIONS}\n{''.join(lines)}" if lines else ""


def try_note(
    concept: GapConcept, try_number: int, *, said: bool, earlier: Sequence[str]
) -> LiteralString:
    """Code's note for the explanation before the question of a new try.

    After probes only, the learner gets a short explanation and a question on the missing part.
    After a reteach, the concept again in a different way, and a new question. The new question
    covers each question of the concept that is still open: see ADR 0034. The earlier questions are
    all those on the concept, so that the tutor can avoid their cases.
    """
    learner = (
        "The learner's message above says what is unclear to them. Use it for the explanation "
        "only: it never changes the question, its short answer, or the mastery criterion."
        if said
        else "The learner chose not to say what is unclear."
    )
    over = "final assessment" if concept.by_assessment else "quiz"
    # A right answer closes each open question, so the new one must ask for all that is missing.
    several = len(concept.not_shown) > 1
    parts = f"{EACH_PART}\n" if several else ""
    still = f"{STILL_ASKS_ALL} " if said else ""
    job = _close_job if concept.close() else _reteach_job
    return (
        f"The {over} is over, and the learner works again on the concept "
        f"{quoted(concept.name)}. This is try {digits(try_number)} of {digits(TRIES)} on it. {learner}\n"
        f"The answers on it that did not show the idea yet:\n{_verdicts(concept)}\n{parts}"
        f"{_others(concept, earlier)}"
        f"{job(concept.name, several=several)} {ANOTHER_CASE} "
        f"{still}{NEW_TRY_FIELDS}"
    )


def _close_job(name: str, *, several: bool) -> LiteralString:
    asks = (
        "that asks for each of those missing parts, and that asks the learner to apply them"
        if several
        else "on that missing part, which asks the learner to apply it"
    )
    return (
        f"The answers were on the way. Explain only the part of {quoted(name)} that was "
        "missing, in a few short sentences. Do not explain the whole concept again, and do not "
        f"repeat the objective. {NEW_QUESTION} {asks}."
    )


def _reteach_job(name: str, *, several: bool) -> LiteralString:
    needs = "each part that is still open" if several else "the part that was missing"
    return (
        f"Explain only {quoted(name)} again, in a different way than before. Do not "
        f"repeat the objective. {NEW_QUESTION} that asks the learner to apply the idea, and that needs "
        f"{needs}."
    )


def last_note(concept: GapConcept) -> LiteralString:
    """Code's note for a concept that has no try left, of the quiz or of the final assessment."""
    # The last try can have closed one part of a procedure, so the note does not say that it failed.
    return (
        f"The learner had their last try on {quoted(concept.name)}. A part of the idea is "
        f"still not shown, so the concept stays open for now, after {digits(TRIES)} tries.\n"
        f"The answers on it that did not show the idea yet:\n{_verdicts(concept)}\n"
        f"Tell the learner so with no blame, and teach {quoted(concept.name)} again in "
        f"full, from its pages. {ASKS_NO_QUESTION}: leave new_try_question, short_answer, and "
        f"mastery_criterion empty. {NO_RATING}"
    )


async def _another_started(db: AsyncSession, conversation: TutorConversation) -> bool:
    """The learner can have written in another objective, and this conversation lacks those texts."""
    other = exists().where(
        TutorConversation.material_id == conversation.material_id,
        TutorConversation.id != conversation.id,
        TutorConversation.state != "not_started",
    )
    return bool(await db.scalar(select(other)))


async def read_history(
    db: AsyncSession, conversation: TutorConversation, claim: Claim, *, said: bool
) -> tuple[History, LiteralString]:
    """The messages before the new turn, and the quotes for the learner's language, if any.

    Said is true when the new turn has a message of the learner.
    """
    history = await history_of(db, conversation, claim.started_at)
    # A new first message has them already.
    if history.opens or not await _another_started(db, conversation):
        return history, ""
    quotes = await language_quotes(db, claim.material_id)
    if quotes and said:
        quotes = f"{MESSAGE_IS_NEWER}{quotes}"
    return history, quotes


def message_with_question(fields: tutor.TutorReply) -> str:
    """What the learner sees of a reply that asks the question of a new try.

    It raises TurnFailed if the reply has no question that Suro can use.
    """
    question = fields.new_try_question.strip()
    # A try needs its question, and the judge needs its criterion.
    if not (question and fields.short_answer.strip() and fields.mastery_criterion.strip()):
        raise TurnFailed("broken")
    return f"{fields.message}\n\n{question}"


def try_question(
    fields: tutor.TutorReply,
    *,
    conversation_id: int,
    concept_id: int,
    question_ids: Sequence[int],
    by_assessment: bool,
    try_number: int,
    now: datetime,
) -> TryQuestion:
    first, *others = question_ids
    return TryQuestion(
        conversation_id=conversation_id,
        concept_id=concept_id,
        quiz_question_id=None if by_assessment else first,
        assessment_question_id=first if by_assessment else None,
        also_counts_for=others,
        try_number=try_number,
        question=fields.new_try_question.strip(),
        short_answer=fields.short_answer,
        mastery_criterion=fields.mastery_criterion,
        created_at=now,
    )


async def explain(replies: TutorReplies, claim: Claim, text: str | None, emit: Emit) -> TutorEvent:
    """The tutor's reply on the concept of the conversation. Text None: the learner skipped."""
    async with replies.database.transaction() as db:
        conversation = await conversation_of(db, claim.material_id)
        if conversation is None:
            raise RuntimeError(f"The material {claim.material_id} has no conversation.")
        history, quotes = await read_history(db, conversation, claim, said=text is not None)
        concept = await concept_in_work(db, conversation)
        earlier = await earlier_questions(db, concept.id)
    state = conversation.state
    question_ids = [q.question_id for q in concept.not_shown]
    try_number = concept.tries + 1
    last = state == "gap_last"
    if last:
        note = last_note(concept)
    elif not question_ids:
        raise RuntimeError(f"The concept {concept.id} has no question for a new try.")
    else:
        note = try_note(concept, try_number, said=text is not None, earlier=earlier)
    said = [] if text is None else [tutor.learner_said(text)]
    asked = {"role": "user", "content": [*said, tutor.note(note + quotes)]}
    reply, fields = await replies.call(
        claim,
        conversation,
        [*history.messages, asked],
        "tutor",
        emit,
        concept_id=concept.id,
        after_refusal="stayed",
    )

    def unchanged(now: TutorConversation) -> bool:
        # The step that this reply holds keeps the learner from leaving the concept meanwhile.
        return now.state == state and now.gap_concept_id == concept.id

    rules: Rules
    if last:
        shown = fields.message

        async def rules(_: AsyncSession, now: TutorConversation) -> None:
            if unchanged(now):
                now.end_gap_work()

    else:
        shown = message_with_question(fields)

        async def rules(db: AsyncSession, now: TutorConversation) -> None:
            if not unchanged(now):
                return
            db.add(
                try_question(
                    fields,
                    conversation_id=now.id,
                    concept_id=concept.id,
                    question_ids=question_ids,
                    by_assessment=concept.by_assessment,
                    try_number=try_number,
                    now=replies.outside.clock.now(),
                )
            )
            now.state = "gap_question"

    turns = [Turn(asked, text), Turn(assistant(reply), shown)]
    doubts = fields.doubted_statements
    return await replies.save_reply(claim, conversation.id, history, turns, doubts, rules)
