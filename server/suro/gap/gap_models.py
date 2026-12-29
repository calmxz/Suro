"""The table of the new tries: the questions that the tutor writes after the quiz."""

from datetime import datetime

from sqlalchemy import ARRAY, CheckConstraint, DateTime, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column

from suro.models import Base


class TryQuestion(Base):
    """The tutor's question for a new try on a concept.

    It counts for each quiz question of the concept that was open when the tutor wrote it: see ADR
    0034. A question in place of one whose answer got no verdict covers the same ones. After the final assessment or a later check decided the concept, it counts for the
    questions of that one: see ADR 0029. A try whose answer got no verdict can have a second
    question: see ADR 0026.
    """

    __tablename__ = "try_questions"
    __table_args__ = (
        CheckConstraint(
            "num_nonnulls(quiz_question_id, assessment_question_id) = 1", name="counts_for_one"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("tutor_conversations.id"))
    concept_id: Mapped[int] = mapped_column(ForeignKey("concepts.id"))
    quiz_question_id: Mapped[int | None] = mapped_column(ForeignKey("quiz_questions.id"))
    # The last question that Suro asked for the part of the check that the learner did not show.
    assessment_question_id: Mapped[int | None] = mapped_column(
        ForeignKey("assessment_questions.id")
    )
    # The IDs of the other questions that it counts for, of the same kind as the one above. Empty
    # for a question from before ADR 0034.
    also_counts_for: Mapped[list[int]] = mapped_column(
        ARRAY(Integer), default=list, server_default="{}"
    )
    try_number: Mapped[int]
    question: Mapped[str]
    short_answer: Mapped[str]
    mastery_criterion: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    @property
    def quiz_question_ids(self) -> list[int]:
        """The quiz questions that it counts for. Empty after the final assessment."""
        first = self.quiz_question_id
        return [] if first is None else [first, *self.also_counts_for]

    @property
    def assessment_question_ids(self) -> list[int]:
        """The questions of the final assessment that it counts for. Empty before it."""
        first = self.assessment_question_id
        return [] if first is None else [first, *self.also_counts_for]
