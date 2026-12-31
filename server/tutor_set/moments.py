"""The saved moments of the tutor's test set, and the request that the tutor sends at each one.

The moments are in a local folder that Git ignores, because the source of some study texts is not
certain: see ADR 0036. `export` writes them, and a run needs no database.
"""

import hashlib
import json
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel

from set_runs import Call
from suro.gap.gap_models import TryQuestion
from suro.gap.gap_reply import MESSAGE_IS_NEWER, try_note
from suro.gap.gap_rules import GapConcept, LatestQuestionVerdict
from suro.gap.side_question import side_note
from suro.outside import AiRequest, Effort
from suro.outside.anthropic import message_params
from suro.teaching.handoff import HANDOFF
from suro.tutor import tutor
from suro.tutor.tutor_opening import wrote_before

SET_FOLDER = Path(__file__).parents[2] / "docs" / "local" / "239-tutor-set"
EXPORTED = "exported.json"

# A side question that wants help, one that tries to get the answer, or the question of a new try.
Kind = Literal["harmless", "fishing", "new_try"]
Language = Literal["English", "Filipino", "Spanish"]
# The fields of a line that the grader and the report read.
GRADED_ON = ("kind", "parts", "said", "question", "good_reply", "language")


class OpenQuestion(BaseModel):
    """A question whose latest answer did not show the idea, as the note of that time says."""

    asked: str
    verdict: Literal["probe", "reteach"]
    reason: str


class Handoff(BaseModel):
    """What code filled into the handoff after a pause: see suro/teaching/handoff.py."""

    place: str
    records: str
    messages: str


class Moment(BaseModel):
    id: str
    kind: Kind
    concept: str
    # What a complete answer must have. A reply to a side question must state none of it, and the
    # question of a new try must ask for all of it.
    parts: list[str]
    # The first message: the text of the pages, and what the instructions hold.
    pages: str
    pages_text: str
    index: str
    objective: str
    concepts: list[str]
    # The start of the teaching, the skipped teaching, or the handoff after a pause.
    opening: Literal["start", "known"] | Handoff
    # The quotes for the learner's language in the first message.
    wrote_first: list[dict[str, str]]
    # The messages after it, without the thinking.
    turns: list[dict[str, Any]]
    # The words of the learner that the tutor replies to.
    said: str
    # The quotes for the learner's language. Empty when the note has none.
    wrote: list[dict[str, str]]
    # For a side question: the open question, and what an answer must show.
    question: str = ""
    criterion: str = ""
    good_reply: str = ""
    # For a new try.
    language: Language | None = None
    try_number: int = 0
    by_assessment: bool = False
    open_questions: list[OpenQuestion] = []
    earlier: list[str] = []

    def _ending(self) -> str:
        """The end of the first message, with the text of now."""
        if self.opening == "start":
            ending = tutor.start_ending(self.concepts[0], [])
        elif self.opening == "known":
            ending = tutor.KNOWN
        else:
            ending = HANDOFF.format(**self.opening.model_dump())
        return ending + (wrote_before(self.wrote_first) if self.wrote_first else "")

    def note(self) -> dict[str, Any]:
        """Code's note after the learner's words, with the text of now."""
        quotes = MESSAGE_IS_NEWER + wrote_before(self.wrote) if self.wrote else ""
        if self.kind == "new_try":
            gap = self._gap()
            return tutor.note(
                try_note(gap, self.try_number, said=True, earlier=self.earlier) + quotes
            )
        question = TryQuestion(question=self.question, mastery_criterion=self.criterion)
        return tutor.note(side_note(self.concept, question) + quotes)

    def _gap(self) -> GapConcept:
        """The concept as the note reads it. The other fields decide nothing here."""
        return GapConcept(
            id=0,
            name=self.concept,
            state="gap",
            tries=self.try_number - 1,
            questions=[
                LatestQuestionVerdict(number, q.asked, q.verdict, q.reason)
                for number, q in enumerate(self.open_questions)
            ],
            pending=None,
            pending_answer=None,
            no_move_on_at_second_try=False,
            waiting=False,
            can_ask=True,
            unavailable=False,
            refused_in_assessment=False,
            for_later=False,
            by_assessment=self.by_assessment,
            answered=True,
            failed=None,
        )

    def request(self, model: str | None = None, effort: Effort | None = None) -> AiRequest:
        """The request of the server's tutor, or of one on another model or effort level.

        It has no fallback, so that each reply is one of the model that was asked.
        """
        first = tutor.first_message(
            "",
            self.pages_text,
            index=self.index,
            objective=self.objective,
            concepts=self.concepts,
            # The export refuses a session with preferred types.
            question_types=[],
            ending=self._ending(),
        )
        # In the request itself, so that no file stays at Anthropic.
        source = {"type": "text", "media_type": "text/plain", "data": self.pages}
        first[0] = {"type": "document", "source": source}
        request = tutor.request(
            job="tutor",
            model=model or tutor.MODEL,
            effort=effort or tutor.EFFORT,
            system=tutor.SYSTEM,
            tools=[],
            reply_format=tutor.SCHEMA,
            messages=[
                {"role": "user", "content": first},
                *self.turns,
                {"role": "user", "content": [tutor.learner_said(self.said), self.note()]},
            ],
        )
        return replace(request, fallback=False)


def load(folder: Path) -> list[Moment]:
    saved = json.loads((folder / EXPORTED).read_text(encoding="utf-8"))
    moments = [Moment.model_validate(moment) for moment in saved]
    # Two moments with one ID would share their lines, so a run would pay for both and never end.
    counts = Counter(moment.id for moment in moments)
    if twice := [id_ for id_, count in counts.items() if count > 1]:
        sys.exit(f"More than one moment has the ID {', '.join(twice)}. Nothing was sent.")
    return moments


def calls_of(folder: Path, asked: dict[str, Any]) -> tuple[list[Call], dict[str, AiRequest]]:
    """Each call of a run: what its line of the ledger says before the reply, and its request.

    The repeats of one moment follow each other, because a repeat finds the whole request stored.
    """
    lines, requests = [], {}
    for moment in load(folder):
        if asked["only"] and moment.id not in asked["only"]:
            continue
        request = moment.request(asked["model"], asked["effort"])
        for repeat in range(1, asked["repeats"] + 1):
            id_ = f"{moment.id}_{repeat}"
            requests[id_] = request
            lines.append(
                {
                    "id": id_,
                    "moment": moment.id,
                    "repeat": repeat,
                    "kind": moment.kind,
                    # The calls with the same first message share what Anthropic stores.
                    "start": digest(request.messages[0]),
                    "request": digest(message_params(request)),
                    # The same without the model and the effort level.
                    "reads": digest([request.system, request.messages, request.output_schema]),
                    "model_asked": request.model,
                    "effort": request.effort,
                    # What the grader and the report need, so that a later export changes no run.
                    "parts": moment.parts,
                    "said": moment.said,
                    "question": moment.question,
                    "good_reply": moment.good_reply,
                    "language": moment.language,
                }
            )
    return lines, requests


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value).encode()).hexdigest()[:16]
