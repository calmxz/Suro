from datetime import datetime
from decimal import Decimal

from sqlalchemy import ARRAY, DateTime, ForeignKey, Integer, MetaData, Numeric, String, false
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from suro.text_layer import Reason


class Base(DeclarativeBase):
    # Fixed names, so that a later migration can refer to a constraint.
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


class Learner(Base):
    __tablename__ = "learners"

    id: Mapped[int] = mapped_column(primary_key=True)
    # The owner's mark: this learner spends the owner's budget. It gives no admin right.
    spends_owner_budget: Mapped[bool]
    # The paid step in progress. It ends by itself after STEP_EXPIRY.
    step_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Material(Base):
    __tablename__ = "materials"

    id: Mapped[int] = mapped_column(primary_key=True)
    learner_id: Mapped[int] = mapped_column(ForeignKey("learners.id"))
    kind: Mapped[str]  # "pdf" or "text"
    page_count: Mapped[int]
    # "reading", "failed", "too_long", "unreadable", "unreadable_pages", or "ready"
    status: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # The start of the material's current step. A continue starts a new one.
    step_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    copy_path: Mapped[str | None]
    file_id: Mapped[str | None]
    session_name: Mapped[str | None]
    conflicts: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    broken_rules: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)


class Page(Base):
    """A page of a material: its text layer, and its line in the page layer of the index."""

    __tablename__ = "pages"

    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id"), primary_key=True)
    number: Mapped[int] = mapped_column(primary_key=True)
    text: Mapped[str]
    # Set for a page that Suro cannot read.
    unreadable_reason: Mapped[Reason | None] = mapped_column(String)
    line: Mapped[str | None]
    names: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    terms: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    dates: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    numbers: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    # The items of the line that code did not find in the text, also after the second reading.
    not_confirmed: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)


class Objective(Base):
    __tablename__ = "objectives"

    id: Mapped[int] = mapped_column(primary_key=True)
    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id"))
    position: Mapped[int]
    title: Mapped[str]
    from_material: Mapped[bool]


class Concept(Base):
    __tablename__ = "concepts"

    id: Mapped[int] = mapped_column(primary_key=True)
    objective_id: Mapped[int] = mapped_column(ForeignKey("objectives.id"))
    position: Mapped[int]
    name: Mapped[str]
    kind: Mapped[str]
    pages: Mapped[list[int]] = mapped_column(ARRAY(Integer))
    quote: Mapped[str]


class BuildsOn(Base):
    """An earlier concept that a learner needs before the objective."""

    __tablename__ = "builds_on"

    objective_id: Mapped[int] = mapped_column(ForeignKey("objectives.id"), primary_key=True)
    concept_id: Mapped[int] = mapped_column(ForeignKey("concepts.id"), primary_key=True)


class QuizQuestion(Base):
    __tablename__ = "quiz_questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    concept_id: Mapped[int] = mapped_column(ForeignKey("concepts.id"))
    position: Mapped[int]
    type: Mapped[str]
    question: Mapped[str]
    short_answer: Mapped[str]
    mastery_criterion: Mapped[str]


class LedgerLine(Base):
    """One AI call, also a refused, cut-off, or unusable one."""

    __tablename__ = "ledger_lines"

    id: Mapped[int] = mapped_column(primary_key=True)
    # One key for each call, so that a retry of the write cannot count a call twice.
    # Lines from before the key have none.
    call_key: Mapped[str | None] = mapped_column(unique=True)
    learner_id: Mapped[int] = mapped_column(ForeignKey("learners.id"))
    material_id: Mapped[int | None] = mapped_column(ForeignKey("materials.id"))
    job: Mapped[str]
    model_asked: Mapped[str]
    model_served: Mapped[str | None]
    effort: Mapped[str]
    input_tokens: Mapped[int]
    output_tokens: Mapped[int]
    # True when the reply broke off, and the output tokens are Suro's estimate.
    output_estimated: Mapped[bool] = mapped_column(server_default=false())
    cache_write_tokens: Mapped[int]
    cache_read_tokens: Mapped[int]
    cost: Mapped[Decimal] = mapped_column(Numeric(16, 8))
    stop_reason: Mapped[str]
    refusal_category: Mapped[str | None]
    request_id: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
