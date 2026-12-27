"""What the jobs on a material share about a reply of the AI."""

import json
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel

from suro.material.text_layer import clean
from suro.outside import TOO_LONG_STOP_REASONS, AiReply

# Postgres text holds neither a NUL nor a lone surrogate, so one must not throw a paid reply away.
Text = Annotated[str, AfterValidator(clean)]

# A call that gave no usable reply.
Failure = Literal["broken", "refused", "cut_off"]
# The same, for a caller that tells a material that is too long from a reply that is.
ReadFailure = Literal[Failure, "too_long"]


def lowercase(value: Any) -> Any:
    """The value in lowercase if it is a text. The API does not promise the case of an enum value."""
    return value.lower() if isinstance(value, str) else value


class UnusableReply(Exception):
    """A reply that code cannot save at all."""


class MaterialTooLong(UnusableReply):
    """The material is too long for the model, or its reply reached the output limit."""


def parsed[Schema: BaseModel](reply: AiReply, job: str, schema: type[Schema]) -> Schema:
    """A reply that ended normally, read into its schema. It raises UnusableReply.

    A reply that reached the output limit raises MaterialTooLong, because a new try would probably
    fail the same way. `read` tells a reply that is too long from a material that is.
    """
    # Only a reply that ended normally is usable, even if a cut-off text is valid JSON.
    if reply.stop_reason == "max_tokens" or reply.stop_reason in TOO_LONG_STOP_REASONS:
        raise MaterialTooLong(f"the {job} stopped with {reply.stop_reason}")
    if reply.stop_reason != "end_turn":
        raise UnusableReply(f"the {job} stopped with {reply.stop_reason}")
    try:
        # Python's reader keeps a lone surrogate escape, which Text then replaces. Pydantic's own
        # reader refuses the whole reply.
        return schema.model_validate(json.loads(reply.text()))
    except ValueError as error:
        # Not the error itself: it quotes the reply, which quotes the material.
        raise UnusableReply(
            f"the {job} is not valid JSON of the schema: {type(error).__name__}"
        ) from None


def read[Schema: BaseModel](reply: AiReply, job: str, schema: type[Schema]) -> Schema | ReadFailure:
    """The reply read into its schema, or the failure of the call."""
    if reply.stop_reason == "refusal":
        return "refused"
    # Not usable, even if the text is valid JSON.
    if reply.stop_reason == "max_tokens":
        return "cut_off"
    try:
        return parsed(reply, job, schema)
    except MaterialTooLong:
        return "too_long"
    except UnusableReply:
        return "broken"


def read_small[Schema: BaseModel](
    reply: AiReply, job: str, schema: type[Schema]
) -> Schema | Failure:
    """The same for a call that does not read the whole material, so "too long" is cut off."""
    result = read(reply, job, schema)
    return "cut_off" if result == "too_long" else result
