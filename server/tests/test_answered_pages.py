"""Code gets the text and the index of a page with the learner's answers in them."""

import re
from pathlib import Path

SERVER = Path(__file__).parents[1] / "suro"
# A column of the page that the learner's answers correct, or the whole row, which has them all.
CORRECTED = re.compile(
    r"\bPage\.(text|line|names|terms|dates|numbers|not_confirmed)\b|\bselect\(\s*Page\b(?!\.)"
)
# These need what was read, or a page that no answer corrects.
READ_AS_IT_WAS = {
    "material/material_reading.py",  # It reads the pages before Suro asks a question.
    "material/reading_questions.py",  # It puts the answers together with the page.
    "review/reading_answers.py",  # It looks for the line of the OCR.
    "tutor/tutor_opening.py",  # It sends the pages of a pasted text.
    "tutor/tutor_queries.py",  # It asks whether a page has any text.
}


def test_code_reads_a_page_with_the_answers_of_the_learner() -> None:
    """To fix it, get the page from answered_pages in suro/material/reading_questions.py."""
    found = {
        file.relative_to(SERVER).as_posix()
        for file in SERVER.rglob("*.py")
        if CORRECTED.search(file.read_text("utf-8"))
    }
    assert found == READ_AS_IT_WAS
