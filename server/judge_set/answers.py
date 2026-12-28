"""The test answers of the judge, and what the judge reads for each one.

A file in questions/ holds one question and its answers. A file in pages/ holds the text of one
page of a material, as the server read it from the PDF.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from suro.judge import judge

SET_FOLDER = Path(__file__).parent


@dataclass(frozen=True)
class SetAnswer:
    id: str
    kind: str
    # The verdicts that a correct judge can give.
    correct: list[judge.Verdict]
    to_judge: judge.AnswerToJudge


def load(folder: Path) -> list[SetAnswer]:
    answers = []
    for file in sorted((folder / "questions").glob("*.json")):
        question = json.loads(file.read_text(encoding="utf-8"))
        pages = [
            (number, page_text(folder, question["material"], number))
            for number in question["pages"]
        ]
        answers += [
            SetAnswer(
                id=f"{file.stem}_{answer['kind']}",
                kind=answer["kind"],
                correct=answer["correct"],
                to_judge=judge.AnswerToJudge(
                    concept=question["concept"],
                    passage=judge.passage(pages, question["quote"]),
                    question=question["question"],
                    criterion=question["criterion"],
                    answer=answer["answer"],
                    try_number=question.get("try_number", 1),
                ),
            )
            for answer in question["answers"]
        ]
    return answers


def page_text(folder: Path, material: str, number: int) -> str:
    return (folder / "pages" / material / f"{number}.txt").read_text(encoding="utf-8")
