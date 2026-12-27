"""The one concept that Suro suggests to work on after a quiz, with the reason."""

from typing import Literal

from pydantic import BaseModel

from suro.gap.gap_rules import GapConcept
from suro.judge.judge import TRIES


class Suggestion(BaseModel):
    # None when no concept can get a new try.
    concept_id: int | None
    # "close": each verdict with no move on is a probe. "first": the first concept that can get
    # a new try. "no_tries_left": each concept that is not explained has had its three tries.
    # "cannot_ask": a concept has a try left, and Suro cannot ask a new try on any one now.
    # "not_checked": Suro could not check an answer, so the concept gets a new question.
    because: Literal["close", "first", "not_checked", "no_tries_left", "cannot_ask"]


def _of_objective(gaps: list[GapConcept]) -> Suggestion | None:
    """The first concept that can get a new try now, and why. None when no concept is a gap.

    It never names a concept with no try left.
    """
    unchecked = next(
        (
            gap
            for gap in gaps
            if not gap.unavailable and (gap.question_waits() or gap.again() == "question")
        ),
        None,
    )
    open_gaps = [gap for gap in gaps if gap.state == "gap" and not gap.unavailable]
    first = next((gap for gap in open_gaps if gap.can_try()), None)
    if first is not None:
        return Suggestion(concept_id=first.id, because="close" if first.close() else "first")
    if unchecked is not None:
        return Suggestion(concept_id=unchecked.id, because="not_checked")
    if not open_gaps:
        return None
    if all(gap.tries >= TRIES for gap in open_gaps):
        return Suggestion(concept_id=None, because="no_tries_left")
    return Suggestion(concept_id=None, because="cannot_ask")


def suggestion(in_results: list[GapConcept], newest: list[GapConcept]) -> Suggestion | None:
    """The suggestion from the objective of the results, or else from the newest objective.

    When neither one gives a concept, the reason is true for both: "no_tries_left" only when no
    concept of the two has a try left. None when neither one has a gap.
    """
    found = [s for s in (_of_objective(in_results), _of_objective(newest)) if s is not None]
    named = next((s for s in found if s.concept_id is not None), None)
    cannot_ask = next((s for s in found if s.because == "cannot_ask"), None)
    return named or cannot_ask or next(iter(found), None)
