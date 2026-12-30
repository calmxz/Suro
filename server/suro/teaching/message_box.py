"""Which text the box on the screen of the teaching takes: a message, what is unclear, or a side question."""

from suro.models import ConversationState, TutorConversation
from suro.tutor.tutor_reply import Said

# The states that take a message to the tutor.
MESSAGE_STATES: tuple[ConversationState, ...] = ("teaching", "offer_open", "ended")


def can_send_again(
    conversation: TutorConversation | None, said: Said, open_question_id: int | None
) -> bool:
    """The box on the screen is the one that the learner sent this text from.

    The open question is the one of a new try that has no answer, if any.
    """
    if conversation is None:
        return False
    if said.try_question_id is not None:
        return said.try_question_id == open_question_id
    if said.unclear_concept_id is None:
        return conversation.state in MESSAGE_STATES
    return (
        conversation.state == "gap_unclear"
        and conversation.gap_concept_id == said.unclear_concept_id
    )
