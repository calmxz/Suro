"""What the screen shows of the final assessment."""

from collections.abc import Mapping
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from suro.assessment.assessment_models import Asks
from suro.assessment.assessment_rules import Assessment, next_due
from suro.judge.judging import being_read, lost_at, readable_again
from suro.models import TutorConversation
from suro.teaching.panel import PanelConcept, PanelObjective

# Why Suro asks the question: the first one on the concept, one more after a probe, or a new one in
# place of a question whose answer Suro could not check.
Because = Literal["first", "close", "not_checked"]


class AssessmentQuestionView(BaseModel):
    id: int
    concept: str
    asks: Asks
    because: Because


class AssessmentView(BaseModel):
    # The learner has got a question of it.
    started: bool
    # The learner is in the questions of an objective, or of a new check.
    running: bool
    # The concept of the new check that runs, by name. The fields on the objective in work are then
    # about the check.
    check_on: str | None
    # The title of the objective in work, or of the next one. None: nothing is left to ask.
    objective: str | None
    # The open question of the objective in work.
    question: AssessmentQuestionView | None
    # Suro still reads at least one answer on the objective in work.
    reading: bool
    # While Suro reads, the time from which the learner can ask Suro to read again.
    read_again_at: datetime | None
    # The answers on the objective in work that the learner can have read again.
    unread: int
    # While Suro writes another question in the background, the time from which the learner can ask
    # for it, because its call is lost then. None: Suro writes none.
    writing_lost_at: datetime | None
    # The learner must ask for another question before the objective in work goes on.
    needs_question: bool
    # Each concept of the objective that the learner answered on last, in the final assessment, on
    # a gap after it, or in a new check. Empty before the first question, and while an objective is in work.
    results: list[PanelConcept]
    # The result of the session: the count of the concepts that Suro could check.
    explained: int
    concept_count: int
    # The names of the concepts that are not explained yet, and of those that are unavailable.
    open_ideas: list[str]
    unavailable: list[str]
    # Every concept that Suro can check is explained, so the session is complete.
    complete: bool


def _question(assessment: Assessment) -> AssessmentQuestionView | None:
    slot = assessment.open_slot()
    if slot is None:
        return None
    before = slot.asked[-2].answer if len(slot.asked) > 1 else None
    because: Because = "first"
    if before is not None:
        because = "close" if before.verdict == "probe" else "not_checked"
    return AssessmentQuestionView(
        id=slot.asked[-1].question.id, concept=slot.concept.name, asks=slot.asks, because=because
    )


def _latest(assessments: Mapping[int, Assessment]) -> tuple[datetime, int] | None:
    """The time of the newest question, and its objective."""
    asked = [
        (q.question.asked_at, q.question.id, objective_id)
        for objective_id, assessment in assessments.items()
        for concept in assessment.concepts
        for slot in [*concept.decided, *concept.slots]
        for q in slot.asked
        if q.question.asked_at is not None
    ]
    if not asked:
        return None
    at, _, objective_id = max(asked)
    return at, objective_id


def assessment_view(
    conversation: TutorConversation,
    assessments: Mapping[int, Assessment],
    panel: Mapping[int, PanelObjective],
    now: datetime,
    *,
    last_quizzed: tuple[datetime, int] | None,
    complete: bool,
) -> AssessmentView:
    """The view, once every objective has had its quiz.

    last_quizzed is the time of the newest answer of a quiz or a new try, and its objective.
    """
    latest = _latest(assessments)
    answered_last = latest
    if latest is not None and last_quizzed is not None and last_quizzed[0] > latest[0]:
        answered_last = last_quizzed
    running = conversation.state == "assessment"
    current = assessments[conversation.objective_id] if running else None
    objective_id = conversation.objective_id if running else next_due(assessments)
    answers = [] if current is None else current.answers
    read = [answer for answer in answers if being_read(answer, now)]
    kept = [objective for objective in panel.values() if not objective.removed]
    concepts = [concept for objective in kept for concept in objective.concepts]
    return AssessmentView(
        started=latest is not None,
        running=running,
        check_on=None if current is None else current.check_on,
        objective=None if objective_id is None else panel[objective_id].title,
        question=None if current is None else _question(current),
        reading=bool(read),
        read_again_at=max((lost_at(answer) for answer in read), default=None),
        unread=sum(readable_again(answer, now) for answer in answers),
        writing_lost_at=None if current is None else current.writing_lost_at(now),
        needs_question=current is not None and current.needs_writing(now),
        results=[] if running or answered_last is None else panel[answered_last[1]].concepts,
        explained=sum(objective.explained for objective in kept),
        concept_count=sum(objective.concept_count for objective in kept),
        open_ideas=[c.name for c in concepts if c.state == "not_yet"],
        unavailable=[c.name for c in concepts if c.state == "unavailable"],
        complete=complete,
    )
