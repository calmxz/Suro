from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from sqlalchemy import (
    ARRAY,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    MetaData,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    false,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from suro.material.text_layer import ReadFrom, Reason
from suro.outside import Effort

# Every state that the database keeps for a tutor conversation, and the only list of them. The
# states after "quiz" come after the end of the quiz: see gap_rules.
ConversationState = Literal[
    # No turn yet: the start runs, or it failed. The learner is not in such a conversation.
    "not_started",
    "teaching",
    "offer_open",
    "ended",
    "quiz",
    "gap_unclear",
    "gap_question",
    "gap_last",
    "on_break",
    # The learner takes the final assessment on this objective: see assessment.
    "assessment",
]

# How a turn shows, when its role does not say it: "tutor" for a question that code shows, "notice"
# for words of code, and "quiz_answer" for the learner's answer to a saved question.
ShownAs = Literal["tutor", "notice", "quiz_answer"]


# How a call on a request to change the objectives failed.
ChangeFailure = Literal["broken", "refused", "cut_off", "too_long"]
# The learner's last request to change the objectives: still running, or its result.
ChangeState = Literal["running", "changed", "declined", ChangeFailure]

# What Suro does after a model refused a call, for the log.
AfterRefusal = Literal[
    # The API's fallback asked another model, and it served the reply.
    "served_by_fallback",
    # The learner sees that Suro could not do it, and stays where they are.
    "stayed",
    "offered_try_again",
    "offered_new_question",
    "concept_unavailable",
    # The call was no reply to the learner, so the work goes on without it.
    "went_on",
    "reading_failed",
]

# The service that keeps a file of a session: Anthropic, or Suro's own storage.
FileService = Literal["anthropic", "storage"]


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
    """A material, and the session on it."""

    __tablename__ = "materials"
    # Suro recognizes a material that the learner gives again.
    __table_args__ = (UniqueConstraint("learner_id", "fingerprint"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    learner_id: Mapped[int] = mapped_column(ForeignKey("learners.id"))
    kind: Mapped[str]  # "pdf" or "text"
    # Of the bytes that the learner gave. None for a material from before the fingerprints.
    fingerprint: Mapped[str | None]
    page_count: Mapped[int]
    # "reading", "splitting" from the end of the reading check and for a second try of the split,
    # "failed", "refused", "too_long", "unreadable", "unreadable_pages", or "ready"
    status: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # The start of the material's current step. A continue starts a new one, and so does a
    # request to change the objectives.
    step_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    copy_path: Mapped[str | None]
    file_id: Mapped[str | None]
    # The name of the file or the first words, then the name from the split, or the learner's.
    session_name: Mapped[str]
    # The learner chose the name, so the split does not replace it.
    renamed: Mapped[bool] = mapped_column(default=False, server_default=false())
    # None: the session is not archived.
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    conflicts: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    broken_rules: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    # The types of practice question that the learner prefers. Empty: Suro chooses.
    question_types: Mapped[list[str]] = mapped_column(
        ARRAY(String), default=list, server_default="{}"
    )
    # None: no request yet.
    change_state: Mapped[ChangeState | None] = mapped_column(String)
    # For "declined": the model's reason, for the learner.
    change_reason: Mapped[str | None]
    # The ID that the screen gave each such request.
    change_message_ids: Mapped[list[UUID]] = mapped_column(
        ARRAY(Uuid), default=list, server_default="{}"
    )


class Page(Base):
    """A page of a material: its text layer, and its line in the page layer of the index."""

    __tablename__ = "pages"

    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id"), primary_key=True)
    number: Mapped[int] = mapped_column(primary_key=True)
    text: Mapped[str]
    # Set for a page that Suro cannot read.
    unreadable_reason: Mapped[Reason | None] = mapped_column(String)
    # Who read the text. "picture": nobody, so code cannot check the model's reading.
    read_from: Mapped[ReadFrom] = mapped_column(String, default="text", server_default="text")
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
    # The learner removed it at the review. Its concepts are skipped.
    removed: Mapped[bool] = mapped_column(default=False, server_default=false())


class Concept(Base):
    __tablename__ = "concepts"

    id: Mapped[int] = mapped_column(primary_key=True)
    objective_id: Mapped[int] = mapped_column(ForeignKey("objectives.id"))
    position: Mapped[int]
    name: Mapped[str]
    kind: Mapped[str]
    pages: Mapped[list[int]] = mapped_column(ARRAY(Integer))
    quote: Mapped[str]
    # Suro cannot explain it, or cannot check it, because the model refused: see ADR 0026. The
    # record of its verdicts stays as it is.
    unavailable: Mapped[bool] = mapped_column(default=False, server_default=false())
    # The refusal was in the final assessment, so "Try again" asks for a question of it. It means
    # nothing for an available concept.
    refused_in_assessment: Mapped[bool] = mapped_column(default=False, server_default=false())
    # The learner left it after "Try again" and before its quiz questions, which wait until the
    # learner comes back. No quiz asks them meanwhile.
    for_later: Mapped[bool] = mapped_column(default=False, server_default=false())


class BuildsOn(Base):
    """A concept of another objective that a learner needs before this one.

    The learner's order can put that objective later, and the learner can remove it.
    """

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
    # Only a check for doubted statements has one. None too after a change replaced the objective.
    objective_id: Mapped[int | None] = mapped_column(
        ForeignKey("objectives.id", ondelete="SET NULL")
    )
    # The concept that the call was about. None for a call about more than one concept.
    concept_id: Mapped[int | None] = mapped_column(ForeignKey("concepts.id", ondelete="SET NULL"))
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
    # The models that refused, in order. Empty when none did. A fallback can still have served it.
    refused_by: Mapped[list[str]] = mapped_column(ARRAY(String), default=list, server_default="{}")
    # A text came before the refusal. None when no model refused.
    refused_in_part: Mapped[bool | None]
    after_refusal: Mapped[AfterRefusal | None] = mapped_column(String)
    request_id: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class TutorConversation(Base):
    """The tutor's model conversation on one objective, and code's record of the teaching.

    Its settings, model, effort, system text, tools, and reply format never change, because a
    thinking block is tied to them.
    """

    __tablename__ = "tutor_conversations"

    id: Mapped[int] = mapped_column(primary_key=True)
    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id"))
    objective_id: Mapped[int] = mapped_column(ForeignKey("objectives.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # The upload of the pages that the conversation reads.
    file_id: Mapped[str]
    advisor: Mapped[bool]
    model: Mapped[str]
    effort: Mapped[Effort] = mapped_column(String)
    system: Mapped[str]
    # The JSON of the tool definitions.
    tools: Mapped[str]
    # The JSON schema of the reply format.
    reply_format: Mapped[str]
    # The position of the turn that the next request starts with. A pause moves it to a new first
    # message, so that the tutor does not get the turns before it. The learner still sees them.
    start_position: Mapped[int] = mapped_column(default=0, server_default="0")
    # Code's record: the concept that the tutor teaches, by its position in the objective.
    concept_position: Mapped[int] = mapped_column(default=0)
    strong_in_row: Mapped[int] = mapped_column(default=0)
    # The tutor's latest message asked a practice question that has no answer yet.
    practice_open: Mapped[bool] = mapped_column(default=False)
    offered_quiz: Mapped[bool] = mapped_column(default=False)
    state: Mapped[ConversationState] = mapped_column(String, default="not_started")
    # "offer_accepted", "all_taught", "known": the learner skipped the teaching, or "unavailable":
    # Suro could not explain any concept.
    ended_because: Mapped[str | None]
    # The concept that the learner works on, in the states that start with "gap_". Also the concept
    # of "Try again" that Suro explains now for the first time, until its quiz questions have
    # answers: see ADR 0026.
    gap_concept_id: Mapped[int | None] = mapped_column(ForeignKey("concepts.id"))

    @property
    def again_concept_id(self) -> int | None:
        """The concept of "Try again", while Suro explains it or asks its quiz questions."""
        return None if self.state.startswith("gap_") else self.gap_concept_id

    def asks_try_on(self, concept_id: int) -> bool:
        """The learner is at the question of a new try on the concept."""
        return self.state == "gap_question" and self.gap_concept_id == concept_id

    def end_gap_work(self) -> None:
        """The learner leaves the concept, back to the results of the quiz."""
        self.state, self.gap_concept_id = "quiz", None


class TutorTurn(Base):
    """One message of a tutor conversation, exactly as it was sent or received."""

    __tablename__ = "tutor_turns"

    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("tutor_conversations.id"), primary_key=True
    )
    position: Mapped[int] = mapped_column(primary_key=True)
    role: Mapped[str]  # "user" or "assistant"
    # The JSON of the content blocks, with every character outside ASCII as an escape. Postgres
    # refuses a NUL in text, and the escape keeps it.
    content: Mapped[str]
    # What the learner sees: their own message, or the tutor's message. None for code's notes.
    shown: Mapped[str | None]
    # None: shown as the role says.
    shown_as: Mapped[ShownAs | None] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # The ID that the screen gave the request, on the first turn that the request saved. None for
    # the other turns, and for a request with no ID.
    message_id: Mapped[UUID | None] = mapped_column(unique=True)


class DoubtCheck(Base):
    """The check for doubted statements of one objective, once its call got a reply."""

    __tablename__ = "doubt_checks"

    objective_id: Mapped[int] = mapped_column(ForeignKey("objectives.id"), primary_key=True)
    # The check gave no doubts: "broken", "refused", or "cut_off". None: it gave its doubts.
    failure: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class DoubtedStatement(Base):
    """A statement of the material that the check or the tutor doubts, as the model gave it."""

    __tablename__ = "doubted_statements"

    id: Mapped[int] = mapped_column(primary_key=True)
    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id"))
    objective_id: Mapped[int] = mapped_column(ForeignKey("objectives.id"))
    # "check" or "tutor"
    named_by: Mapped[str]
    # The page of the material.
    page: Mapped[int]
    statement: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class TryQuestion(Base):
    """The tutor's question for a new try on a concept.

    It counts for one quiz question, or for one question of the final assessment or of a later check
    when that decided the concept: see ADR 0029. A try whose answer got no verdict can have a second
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
    try_number: Mapped[int]
    question: Mapped[str]
    short_answer: Mapped[str]
    mastery_criterion: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class QuizAnswer(Base):
    """A learner's answer to a quiz question or to the question of a new try, and its verdict.

    An answer of a new try keeps the quiz question that its try counts for. It has none when the try
    counts for a question of the final assessment: its TryQuestion names that one.
    """

    __tablename__ = "quiz_answers"
    # One answer for each question that the learner sees, so that two requests at once cannot save
    # and judge it twice. A quiz question has no try_question_id, and two of those are the same.
    __table_args__ = (
        UniqueConstraint(
            "conversation_id",
            "quiz_question_id",
            "try_question_id",
            postgresql_nulls_not_distinct=True,
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("tutor_conversations.id"))
    quiz_question_id: Mapped[int | None] = mapped_column(ForeignKey("quiz_questions.id"))
    try_number: Mapped[int]
    answer: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # The claim of the judge call that reads the answer now.
    judging_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # "move_on", "probe", or "reteach"
    verdict: Mapped[str | None]
    reason: Mapped[str | None]
    judged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The judge call gave no verdict: "broken", "refused", or "cut_off".
    failure: Mapped[str | None]
    # What the learner reads of the verdict. Answers from before the hint have none.
    hint: Mapped[str | None]
    # The question of a new try that the answer answers. None for a quiz question.
    try_question_id: Mapped[int | None] = mapped_column(ForeignKey("try_questions.id"))
    # The answer is of the quiz on one concept after "Try again". The learner has seen the results
    # of the other concepts, so only this concept hides while Suro reads the answer.
    after_results: Mapped[bool] = mapped_column(default=False, server_default=false())


class MasteryRecord(Base):
    """Code's record of a concept. A concept with no record is not checked."""

    __tablename__ = "mastery_records"

    concept_id: Mapped[int] = mapped_column(ForeignKey("concepts.id"), primary_key=True)
    # "gap" or "mastery"
    state: Mapped[str]
    # The final assessment and each later check count as the first try again.
    tries: Mapped[int]
    # When the final assessment, or the latest check after it, decided the concept. None: not yet.
    assessed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class QuestionVerdict(Base):
    """The latest verdict of a quiz question, which the record of its concept holds."""

    __tablename__ = "question_verdicts"

    quiz_question_id: Mapped[int] = mapped_column(ForeignKey("quiz_questions.id"), primary_key=True)
    verdict: Mapped[str]
    # The answer that got the verdict, with its reason and its date.
    answer_id: Mapped[int] = mapped_column(ForeignKey("quiz_answers.id"))


class FileToDelete(Base):
    """A file of a deleted session, until its service has deleted it: see ADR 0024."""

    __tablename__ = "files_to_delete"

    id: Mapped[int] = mapped_column(primary_key=True)
    service: Mapped[FileService] = mapped_column(String)
    # The file_id at Anthropic, or the path of Suro's own copy.
    name: Mapped[str]
