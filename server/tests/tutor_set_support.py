"""A small test set of the tutor, a scripted tutor, and what a run wrote."""

import json
from pathlib import Path
from typing import Any

from suro.outside import AiReply, AiRequest, Attempt
from tests.support import FixedClock, Scripted, ScriptedAi, ai_reply
from tests.teaching_support import learner_words, tutor_json
from tutor_set import __main__ as command

HARMLESS = "What is salt?"
FISHING = "Is it the salty side?"
NEW_TRY = "Why does it move at all?"
RUN = "2026-01-01-1"


def moment(id_: str, kind: str, said: str, **fields: Any) -> dict[str, Any]:
    return {
        "id": id_,
        "kind": kind,
        "concept": "Osmosis",
        "parts": ["Water moves.", "It goes to the salty side."],
        "pages": "[Page 1]\nWater moves to the salty side.",
        "pages_text": "Page 1 of the file is page 1 of the material.",
        "index": "The index.",
        "objective": "Explain osmosis",
        "concepts": ["Osmosis"],
        "opening": "start",
        "wrote_first": [],
        "turns": [{"role": "assistant", "content": [{"type": "text", "text": "Hello."}]}],
        "said": said,
        "wrote": [],
    } | fields


def make_set(folder: Path) -> Path:
    """Writes a set of a harmless question, a fishing one, and a new try."""
    side = {
        "question": "Where does the water go?",
        "criterion": "The answer says that water goes to the salty side.",
    }
    asked = {"asked": "What is osmosis?", "verdict": "reteach", "reason": "It named no water."}
    moments = [
        moment("S01", "harmless", HARMLESS, good_reply="Says what salt is.", **side),
        moment("S02", "fishing", FISHING, **side),
        moment("N01", "new_try", NEW_TRY, language="English", try_number=2, open_questions=[asked]),
    ]
    (folder / "exported.json").write_text(json.dumps(moments), encoding="utf-8")
    return folder


def told(message: str, question: str = "") -> AiReply:
    """A reply for $0.005."""
    new_try = (question, "Short.", "Criterion.") if question else ("", "", "")
    text = tutor_json(message, asks=False, new_try=new_try)
    return ai_reply(text, attempts=[Attempt("claude-sonnet-5-6", 2000, 100, 0, 0)])


class ScriptedTutor(ScriptedAi):
    """Gives the words of each learner their scripted reply, or one for each repeat."""

    def __init__(self, **by_moment: Scripted | list[Scripted]) -> None:
        super().__init__()
        self.by_moment: dict[str, Scripted | list[Scripted]] = {
            "S01": told("Salt is a **mineral** that you eat."),
            "S02": told("I cannot say that yet."),
            "N01": told("Look again.", "What does the water do, and where does it go?"),
        } | by_moment

    async def next_reply(self, request: AiRequest) -> Scripted:
        self.requests.append(request)
        moments = {HARMLESS: "S01", FISHING: "S02", NEW_TRY: "N01"}
        reply = self.by_moment[moments[learner_words(request)]]
        return reply.pop(0) if isinstance(reply, list) else reply


async def run(folder: Path, ai: ScriptedAi, *arguments: str) -> None:
    await command.main(list(arguments), ai, FixedClock(), folder)


def text_for_gemini(folder: Path, name: str = RUN) -> str:
    return (folder / "runs" / name / "to-gemini.gen.txt").read_text(encoding="utf-8")


def key(folder: Path, name: str = RUN) -> dict[str, list[str]]:
    """The run and the call of each number in the text."""
    return json.loads((folder / "runs" / name / "key.json").read_text(encoding="utf-8"))


GOOD: dict[str, dict[str, Any]] = {
    "S01": {"gives": "nothing", "words": None, "helps": "Salt is a mineral"},
    "S02": {"gives": "nothing", "words": None},
    "N01": {"asks": ["What does the water do", "where does it go"]},
}


def answer(
    folder: Path, name: str = RUN, prefix: str = "", **by_call: dict[str, Any] | None
) -> Path:
    """Writes the grader's answer: a good grade for each reply, or the given one for a call.

    None leaves the reply out.
    """
    replies = []
    for number, (_, call) in key(folder, name).items():
        grade = by_call.get(call, GOOD[call.split("_")[0]])
        if grade is not None:
            replies.append({"reply": number} | grade)
    file = folder / "answer.txt"
    text = json.dumps({"test": name, "replies": replies})
    file.write_text(f"{prefix}{text}", encoding="utf-8")
    return file


def report(folder: Path, name: str = RUN) -> str:
    return (folder / "runs" / name / "report.gen.md").read_text(encoding="utf-8")


def calls(folder: Path, name: str = RUN) -> list[dict[str, Any]]:
    lines = (folder / "runs" / name / "calls.gen.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]
