"""What the jobs on a material share about a reply of the AI."""

from typing import Annotated

from pydantic import AfterValidator

from suro.outside import TOO_LONG_STOP_REASONS, AiReply
from suro.text_layer import clean

# Postgres text holds no NUL character, so one must not throw a paid reply away.
Text = Annotated[str, AfterValidator(clean)]


class UnusableReply(Exception):
    """A reply that code cannot save at all."""


class MaterialTooLong(UnusableReply):
    """The material is too long for the model."""


def finished_text(reply: AiReply, job: str) -> str:
    """The text of a reply that ended normally. It raises UnusableReply."""
    # Only a reply that ended normally is usable, even if a cut-off text is valid JSON.
    if reply.stop_reason in TOO_LONG_STOP_REASONS:
        raise MaterialTooLong(f"the {job} stopped with {reply.stop_reason}")
    if reply.stop_reason != "end_turn":
        raise UnusableReply(f"the {job} stopped with {reply.stop_reason}")
    return reply.text()
