"""Which text the box on the screen of the teaching takes: a message, or what is unclear."""

from suro.models import ConversationState, TutorConversation
from suro.tutor.tutor_reply import Said

# The states that take a message to the tutor.
MESSAGE_STATES: tuple[ConversationState, ...] = ("teaching", "offer_open", "ended")


def can_send_again(conversation: TutorConversation | None, said: Said) -> bool:
    """The box on the screen is the one that the learner sent this text from."""
    if conversation is None:
        return False
    if said.unclear_concept_id is None:
        return conversation.state in MESSAGE_STATES
    return (
        conversation.state == "gap_unclear"
        and conversation.gap_concept_id == said.unclear_concept_id
    )
