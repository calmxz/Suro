"""The tutor's replies while it teaches an objective: the start, and each reply to a message.

A refused explanation that opens a concept makes the concept unavailable, and the next concept
comes in the same reply: see ADR 0026.
"""

from collections.abc import Awaitable, Callable
from functools import partial
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from suro import tutor
from suro.handoff import History, history_of, question_open
from suro.materials import Claim
from suro.models import Concept, TutorConversation
from suro.outside import AiReply
from suro.quiz_queries import add_turn, answers_of, begin_quiz, open_item, quiz_order
from suro.tutor_events import (
    Emit,
    Events,
    Replied,
    Restarted,
    TurnFailed,
    TutorEvent,
    failure_detail,
    opening_failure_detail,
)
from suro.tutor_opening import open_conversation
from suro.tutor_queries import concept_taught, conversation_of
from suro.tutor_reply import Rules, Turn, TutorReplies, assistant, notice, unavailable_words

# Strong practice answers in a row that bring the early offer of the quiz, once for each
# objective. A trial rule: see the owner's decisions on #58.
STRONG_IN_ROW = 2


def record(
    conversation: TutorConversation,
    rating: tutor.Rating,
    asks: bool,
    following: int | None,
    count: int,
) -> None:
    """Code's rules after a tutor reply. The rating counts only for an open practice question.

    Following is the position of the next concept that Suro can explain. None: no concept is left.
    """
    # After the teaching, a reply changes nothing of code's record.
    if conversation.state == "ended":
        return
    if conversation.state == "not_started":
        conversation.state = "teaching"
    was_open = conversation.practice_open
    if not was_open:
        rating = "none"
    # A message that is not an answer leaves the question open.
    conversation.practice_open = asks or (was_open and rating == "none")
    if conversation.gap_concept_id is not None:
        # "Try again" teaches one concept, and the teaching of the objective does not move.
        if rating == "strong":
            conversation.state = "ended"
        return
    if rating == "strong":
        conversation.strong_in_row += 1
        conversation.concept_position = count if following is None else following
    elif rating == "weak":
        conversation.strong_in_row = 0
    if conversation.concept_position >= count:
        conversation.state, conversation.ended_because = "ended", "all_taught"
    elif conversation.strong_in_row >= STRONG_IN_ROW and not conversation.offered_quiz:
        conversation.state, conversation.offered_quiz = "offer_open", True


async def open_its_quiz(db: AsyncSession, conversation: TutorConversation) -> None:
    """The explanation after "Try again" is over. The quiz questions of the concept come next, if any.

    The learner stays with the concept until its quiz is over. Before the first quiz of the
    current objective, that quiz asks the questions, so nothing holds the learner there.
    """
    conversation.state = "ended"
    answers = await answers_of(db, conversation.id)
    if open_item(await quiz_order(db, conversation.objective_id), answers) is None:
        conversation.state = "quiz" if answers else "ended"
        conversation.gap_concept_id = None
        return
    newest = await db.scalar(
        select(func.max(TutorConversation.id)).where(
            TutorConversation.material_id == conversation.material_id,
            TutorConversation.state != "not_started",
        )
    )
    if not answers and conversation.id == newest:
        conversation.gap_concept_id = None


async def leave_for_later(
    db: AsyncSession, conversation: TutorConversation, concept_id: int
) -> None:
    """The learner leaves the concept of "Try again". Its quiz questions wait, if it has any."""
    items = await quiz_order(db, conversation.objective_id)
    if any(item.question.concept_id == concept_id for item in items):
        await db.execute(update(Concept).where(Concept.id == concept_id).values(for_later=True))
    answered = await answers_of(db, conversation.id)
    conversation.state = "quiz" if answered else "ended"
    conversation.gap_concept_id, conversation.practice_open = None, False


def recorded(rating: tutor.Rating, *, asks: bool, following: int | None, count: int) -> Rules:
    """The rules of a teaching reply: code's record of the teaching."""

    async def rules(db: AsyncSession, conversation: TutorConversation) -> None:
        was_teaching = conversation.state in ("teaching", "offer_open")
        record(conversation, rating, asks, following, count)
        ended = was_teaching and conversation.state == "ended"
        if ended and conversation.gap_concept_id is not None:
            await open_its_quiz(db, conversation)

    return rules


def next_position(concepts: list[Concept], after: int) -> int | None:
    """The position of the first concept after this position that Suro can explain."""
    return next(
        (n for n, c in enumerate(concepts) if n > after and not c.unavailable),
        None,
    )


async def go_on[T](
    replies: TutorReplies,
    conversation_id: int,
    concepts: list[Concept],
    after: int,
    emit: Emit,
    explain: Callable[[int | None, list[str]], Awaitable[T]],
) -> tuple[T, int | None, list[str]]:
    """Explains the next concept that no model refuses.

    Explain gets the position of the concept, or None when no concept is left, and the names of
    those that Suro skips. Returns its result with both.
    """
    while True:
        position = next_position(concepts, after)
        skipped = [c.name for c in concepts[after + 1 : position] if c.unavailable]
        if skipped:
            emit(Restarted(text=unavailable_words(skipped)))
        try:
            return await explain(position, skipped), position, skipped
        except TurnFailed as failed:
            if failed.failure != "refused" or position is None:
                raise
        await replies.mark_unavailable(conversation_id, concepts[position].id)
        concepts[position].unavailable = True


def start(replies: TutorReplies, claim: Claim, objective_id: int) -> Events:
    return replies.run(
        claim,
        lambda emit: _start(replies, claim, objective_id, emit),
        words=partial(failure_detail, first=True),
    )


def answer(replies: TutorReplies, claim: Claim, text: str) -> Events:
    return replies.run(
        claim,
        lambda emit: _answer(replies, claim, text, emit),
        words=partial(failure_detail, first=False),
    )


def know(replies: TutorReplies, claim: Claim, objective_id: int) -> Events:
    """Opens the quiz of an objective whose teaching the learner skips. No tutor call runs."""
    return replies.run(
        claim, lambda _: _know(replies, claim, objective_id), words=opening_failure_detail
    )


async def _start(replies: TutorReplies, claim: Claim, objective_id: int, emit: Emit) -> TutorEvent:
    opened = await open_conversation(
        replies.database, replies.outside, replies.form, claim, objective_id
    )
    conversation, concepts = opened.conversation, opened.concepts
    # The check runs beside the tutor's first call.
    replies.checks.start(opened.pages_to_check)

    async def explain(
        position: int | None, skipped: list[str]
    ) -> tuple[dict[str, Any], tuple[AiReply, tutor.TutorReply] | None]:
        if position is None:
            return opened.first(tutor.start_ending(None, skipped)), None
        concept = concepts[position]
        first = opened.first(tutor.start_ending(concept.name, skipped))
        replied = await replies.call(
            claim,
            conversation,
            [first],
            "tutor",
            emit,
            concept_id=concept.id,
            after_refusal="concept_unavailable",
        )
        return first, replied

    (first, replied), position, skipped = await go_on(
        replies, conversation.id, concepts, -1, emit, explain
    )
    history = History([first], 0, opens=True)
    turns: list[Turn] = []
    doubts: list[tutor.Doubt] = []
    if replied is not None:
        reply, fields = replied
        turns, doubts = [Turn(assistant(reply), fields.message)], fields.doubted_statements

    async def rules(_: AsyncSession, now: TutorConversation) -> None:
        if replied is None or position is None:
            # The conversation still counts as started, so that the next objective can open.
            now.state, now.ended_because = "ended", "unavailable"
            now.concept_position = len(concepts)
            return
        now.concept_position = position
        record(now, "none", replied[1].asks_practice_question, None, len(concepts))

    return await replies.save_reply(
        claim, conversation.id, history, turns, doubts, rules, skipped=skipped
    )


async def _know(replies: TutorReplies, claim: Claim, objective_id: int) -> TutorEvent:
    """Saves the first message, so that the tutor has the pages when the learner has a gap."""
    opened = await open_conversation(
        replies.database, replies.outside, replies.form, claim, objective_id
    )
    now = replies.outside.clock.now()
    content = opened.first(tutor.KNOWN)["content"]
    async with replies.database.transaction() as db:
        conversation = await db.get_one(
            TutorConversation, opened.conversation.id, with_for_update=True
        )
        await add_turn(db, conversation.id, content, None, now, position=0)
        conversation.ended_because = "known"
        if not await begin_quiz(db, conversation, now):
            raise RuntimeError(f"The objective {objective_id} has no quiz question.")
    replies.checks.start(opened.pages_to_check)
    return Replied()


async def _answer(replies: TutorReplies, claim: Claim, text: str, emit: Emit) -> TutorEvent:
    async with replies.database.transaction() as db:
        conversation = await conversation_of(db, claim.material_id)
        if conversation is None:
            raise RuntimeError(f"The material {claim.material_id} has no conversation.")
        history = await history_of(db, conversation, claim.started_at)
        concepts = list(
            await db.scalars(
                select(Concept)
                .where(Concept.objective_id == conversation.objective_id)
                .order_by(Concept.position)
            )
        )
        items = await quiz_order(db, conversation.objective_id)
        quiz_follows = open_item(items, await answers_of(db, conversation.id)) is not None
    said = tutor.learner_said(text)
    # After the teaching has ended, no concept is the current one.
    current = None if conversation.state == "ended" else concept_taught(conversation, concepts)
    call = partial(
        replies.call, claim, conversation, concept_id=None if current is None else current.id
    )
    # Only the rating call rates.
    rating: tutor.Rating = "none"
    following: int | None = None
    if current is not None and question_open(conversation):
        # One call rates the answer, code chooses the move, and one call writes it.
        asked = {"role": "user", "content": [said, tutor.note(tutor.rating_note(current.name))]}
        rated, rating_fields = await call(
            [*history.messages, asked], "tutor_rating", None, after_refusal="stayed"
        )
        rating = rating_fields.rating

        async def move(
            position: int | None, skipped: list[str]
        ) -> tuple[dict[str, Any], AiReply, tutor.TutorReply]:
            name = None if position is None else concepts[position].name
            # At the end, the tutor must not say that it taught what it did not.
            left_out = [c.name for c in concepts if c.unavailable] if name is None else skipped
            # After "Try again", an early quiz can have cut the teaching short.
            whole = not left_out and conversation.gap_concept_id is None
            note = tutor.move_note(rating, current.name, name, left_out, all_taught=whole)
            moved = {"role": "user", "content": [tutor.note(note)]}
            messages = [*history.messages, asked, assistant(rated), moved]
            if position is None:
                return moved, *await call(messages, "tutor_move", emit, after_refusal="stayed")
            replied = await call(
                messages,
                "tutor_move",
                emit,
                concept_id=concepts[position].id,
                after_refusal="concept_unavailable",
            )
            return moved, *replied

        skipped: list[str] = []
        if rating == "strong" and conversation.gap_concept_id is None:
            (moved, reply, fields), following, skipped = await go_on(
                replies, conversation.id, concepts, conversation.concept_position, emit, move
            )
        else:
            # The tutor stays on the concept, or "Try again" has taught its one concept.
            moved, reply, fields = await move(None, skipped)
        turns = [Turn(asked, text), Turn(assistant(rated)), notice(moved, skipped)]
        doubts = [*rating_fields.doubted_statements, *fields.doubted_statements]
    else:
        if current is not None:
            note = tutor.no_question_note(current.name)
        else:
            note = tutor.ENDED_NOTE if quiz_follows else tutor.ENDED_WITH_NO_QUIZ_NOTE
        asked = {"role": "user", "content": [said, tutor.note(note)]}
        reply, fields = await call(
            [*history.messages, asked], "tutor", emit, after_refusal="stayed"
        )
        turns, doubts = [Turn(asked, text)], fields.doubted_statements
    turns.append(Turn(assistant(reply), fields.message))
    rules = recorded(
        rating, asks=fields.asks_practice_question, following=following, count=len(concepts)
    )
    return await replies.save_reply(claim, conversation.id, history, turns, doubts, rules)
