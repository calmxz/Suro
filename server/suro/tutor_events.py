"""The events of a tutor reply, and the words of its failures."""

import asyncio
from collections.abc import Callable
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from suro.models import ConversationState

# What the screen shows: the states of the database, and one that it never keeps. The database keeps
# "quiz", and the screen says "results" once every question has an answer. The screen says
# "not_started" until a conversation of the material has a turn.
TeachingState = Literal["results", ConversationState]
Failure = Literal["broken", "cut_off", "no_pages", "refused", "too_long"]

TRY_AGAIN = "Try again."
SEND_AGAIN = "Send your message again."


class TextPiece(BaseModel):
    """The next piece of the tutor's message."""

    type: Literal["text"] = "text"
    text: str


class Restarted(BaseModel):
    """The text of the reply so far goes, and this text takes its place.

    A model refused to explain a concept, and Suro goes on with the next one in the same reply.
    """

    type: Literal["restarted"] = "restarted"
    text: str


class Replied(BaseModel):
    """The reply is saved. The learner app gets it with the view of the teaching: see teaching."""

    type: Literal["replied"] = "replied"


class Failed(BaseModel):
    """The reply failed. The learner app removes the text of the reply so far."""

    type: Literal["failed"] = "failed"
    detail: str


TutorEvent = Annotated[TextPiece | Restarted | Replied | Failed, Field(discriminator="type")]
type Emit = Callable[[TutorEvent], None]
type Events = asyncio.Queue[TutorEvent | None]


class TurnFailed(Exception):
    def __init__(self, failure: Failure) -> None:
        super().__init__(failure)
        self.failure = failure


def failure_detail(failure: Failure, *, first: bool) -> str:
    """Words that blame neither the learner nor the material, and name no refusal category.

    First is true for the first reply, and false for a reply to a learner's message. A refused
    first reply is no failure: see teaching_reply. A later reply to no text passes true for
    cut_off and broken only: see failure_with_no_text in gap_reply.
    """
    again = TRY_AGAIN if first else SEND_AGAIN
    if failure == "no_pages":
        return "Suro found no page of this material that it can teach this objective from."
    if failure == "refused":
        return "Suro cannot reply to this message. Write it in other words."
    if failure == "cut_off":
        return f"Suro's reply grew too long and stopped. {again}"
    if failure == "too_long":
        if first:
            return "The pages of this objective are more than Suro can read at once."
        return "This conversation is too long for Suro to go on."
    return f"Suro's reply broke off. {again}"


def opening_failure_detail(failure: Failure) -> str:
    """Words when Suro could not open the quiz of an objective that the learner knows."""
    if failure == "no_pages":
        return failure_detail(failure, first=True)
    return "Suro could not open this quiz. Try again."
