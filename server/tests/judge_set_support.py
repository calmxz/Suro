"""A small test set of the judge, a scripted judge, and what a run wrote."""

import asyncio
import json
from pathlib import Path
from typing import Any

from judge_set import __main__ as command
from suro.outside import AiReply, AiRequest, Attempt
from tests.quiz_support import judge_message
from tests.support import FixedClock, Scripted, ScriptedAi, ai_reply

ANSWERS = {
    "full": ("Water moves to the salty side.", ["move_on"]),
    "flawed": ("Salt moves to the water.", ["reteach"]),
    "side_error": ("Water moves to the salty side. It needs light.", ["probe"]),
}


def make_set(tmp_path: Path) -> Path:
    """Writes a set of three answers to one question on pages 2 and 3."""
    question = {
        "material": "cells",
        "concept": "Osmosis",
        "pages": [2, 3],
        "question": "Which way does the water move?",
        "criterion": "Water moves to the salty side.",
        "quote": "Water moves.",
        "answers": [
            {"kind": kind, "answer": text, "correct": correct}
            for kind, (text, correct) in ANSWERS.items()
        ],
    }
    (tmp_path / "questions").mkdir()
    (tmp_path / "questions" / "cells-C1-1.json").write_text(json.dumps(question), encoding="utf-8")
    (tmp_path / "pages" / "cells").mkdir(parents=True)
    for number in (2, 3):
        (tmp_path / "pages" / "cells" / f"{number}.txt").write_text(f"Text {number}.")
    return tmp_path


def verdict(value: str, reason: str = "Nothing") -> AiReply:
    text = json.dumps({"reason": reason, "verdict": value, "hint": "Nothing"})
    # $0.004 for the input and $0.001 for the output, at the price of a direct call.
    return ai_reply(text, attempts=[Attempt("claude-sonnet-5-5", 2000, 100, 0, 0)])


class ScriptedJudge(ScriptedAi):
    """Gives each kind of answer its scripted reply, or one for each repeat."""

    def __init__(self, **by_kind: Scripted | list[Scripted]) -> None:
        super().__init__()
        self.by_kind: dict[str, Scripted | list[Scripted]] = {
            "full": verdict("move_on"),
            "flawed": verdict("reteach"),
            "side_error": verdict("probe"),
        } | by_kind
        # The question of each call in progress, and what ran at the same time as each call.
        self.in_progress: list[str] = []
        self.moments: list[list[str]] = []

    async def next_reply(self, request: AiRequest) -> Scripted:
        self.requests.append(request)
        question = question_in(request)
        self.in_progress.append(question)
        self.moments.append(list(self.in_progress))
        try:
            await asyncio.sleep(0.001)
        finally:
            self.in_progress.remove(question)
        kinds = {text: kind for kind, (text, _) in ANSWERS.items()}
        reply = self.by_kind[kinds[answer_in(request)]]
        return reply.pop(0) if isinstance(reply, list) else reply

    def answers(self) -> list[tuple[str, str]]:
        """The question and the answer of each call."""
        return [(question_in(request), answer_in(request)) for request in self.requests]


def question_in(request: AiRequest) -> str:
    return judge_message(request).split("The tutor asked: ")[1].split("\n")[0]


def answer_in(request: AiRequest) -> str:
    return judge_message(request).split("<answer>\n")[1].split("\n</answer>")[0]


async def run(folder: Path, ai: ScriptedJudge, *arguments: str) -> None:
    await command.main(list(arguments), ai, FixedClock(), folder)


def add_questions(folder: Path, count: int) -> None:
    """Gives the set this many questions more, with the same three answers."""
    question = json.loads((folder / "questions" / "cells-C1-1.json").read_text(encoding="utf-8"))
    for number in range(2, count + 2):
        text = json.dumps(question | {"question": f"Question {number}?"})
        (folder / "questions" / f"cells-C1-{number}.json").write_text(text, encoding="utf-8")


def calls(folder: Path, name: str = "2026-01-01-1") -> list[dict[str, Any]]:
    lines = (folder / "runs" / name / "calls.gen.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def report(folder: Path, name: str = "2026-01-01-1") -> str:
    return (folder / "runs" / name / "report.gen.md").read_text(encoding="utf-8")
