"""Which text the box on the screen of the teaching takes: a message, or what is unclear."""

from suro.material.materials import Claim
from suro.models import ConversationState, TutorConversation

# The states that take a message to the tutor.
MESSAGE_STATES: tuple[ConversationState, ...] = ("teaching", "offer_open", "ended")


def can_send_again(conversation: TutorConversation | None, claim: Claim) -> bool:
    """The box on the screen is the one that the learner sent the text of this request from."""
    if conversation is None:
        return False
    if claim.unclear_concept_id is None:
        return conversation.state in MESSAGE_STATES
    return (conversation.state, conversation.gap_concept_id) == (
        "gap_unclear",
        claim.unclear_concept_id,
    )
