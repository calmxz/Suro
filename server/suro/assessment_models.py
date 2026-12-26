"""The tables of the final assessment: its questions, and the learner's answers."""

from datetime import datetime
from typing import Literal

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from suro.models import Base

# What a question asks: to use the concept, or to explain why a procedure or a calculation works.
Asks = Literal["use", "why"]


class AssessmentQuestion(Base):
    """A question that the question writer wrote for the final assessment, on one concept.

    The questions on one concept with the same `asks` stand for one question of the assessment: the
    first one, and then the one more after a probe, or the new one after an answer that Suro could
    not check. They count in the order of their IDs.

    A later check of one concept has the same form as the final assessment, and its own questions:
    see ADR 0029.
    """

    __tablename__ = "assessment_questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    concept_id: Mapped[int] = mapped_column(ForeignKey("concepts.id"))
    asks: Mapped[Asks] = mapped_column(String)
    # 1: the final assessment. Each later check of the concept has the next number.
    check_number: Mapped[int] = mapped_column(default=1, server_default="1")
    question: Mapped[str]
    short_answer: Mapped[str]
    mastery_criterion: Mapped[str]
    # The start of the step whose call wrote it.
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # None: the learner has not seen it. It waits in reserve.
    asked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AssessmentAnswer(Base):
    """The learner's one answer to a question, and its verdict. The fields are as in QuizAnswer."""

    __tablename__ = "assessment_answers"

    question_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_questions.id"), primary_key=True
    )
    answer: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    judging_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    verdict: Mapped[str | None]
    reason: Mapped[str | None]
    hint: Mapped[str | None]
    judged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failure: Mapped[str | None]
