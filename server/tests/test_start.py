"""The start of the server, which a learner waits for when the server slept."""

import subprocess
import sys

from tests.support import SERVER_FOLDER


def run(code: str) -> str:
    # A process of its own, because the tests load every library.
    result = subprocess.run(
        [sys.executable, "-c", code], check=True, cwd=SERVER_FOLDER, capture_output=True, text=True
    )
    return result.stdout.strip()


LOADED = "print([name for name in ('anthropic', 'google.cloud.storage', 'pypdf') if name in sys.modules])"


def test_the_start_does_not_load_what_the_first_page_does_not_need() -> None:
    assert run(f"import sys, suro.main; {LOADED}") == "[]"


def test_the_libraries_load_after_the_start() -> None:
    code = "import sys, suro.main; from suro.outside.anthropic import load_libraries"
    assert run(f"{code}; load_libraries(); {LOADED}") == "['anthropic']"
