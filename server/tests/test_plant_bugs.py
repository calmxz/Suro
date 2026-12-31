"""The bugs of plant_bugs.py: what it plants, and in which lines."""

from collections.abc import Iterator
from pathlib import Path

import pytest

import plant_bugs
from plant_bugs import NoResult, bugs_in, caught_by, changed_lines, failure


@pytest.mark.parametrize(
    ("line", "planted"),
    [
        ("raise ValueError(name)", "pass"),
        ("await db.flush()", "pass"),
        ("learner.step = None", "pass"),
        ("ready = count < limit", "ready = ((count) <= (limit))"),
        ("ready = a and not b", "ready = ((a) or (not b))"),
        ("ready = not b", "ready = (b)"),
        ("return True", "return False"),
        # The place of a bug is counted in bytes, and this letter has two.
        ('ready = "é" == name', 'ready = (("é") != (name))'),
        ("ready = (a or b) is c", "ready = ((a or b) is not (c))"),
        ("ready = a not in b", "ready = ((a) in (b))"),
        ("ready = a or b", "ready = ((a) and (b))"),
        ("raise Refused(\n        409,\n    )", "pass"),
    ],
)
@pytest.mark.parametrize("line_end", ["\n", "\r\n"])
def test_a_bug_changes_only_its_own_statement(line: str, planted: str, line_end: str) -> None:
    def source(middle: str) -> bytes:
        lines = ["async def work():", "    first = 1", f"    {middle}", "    last = 2", ""]
        return "\n".join(lines).replace("\n", line_end).encode()

    [bug] = bugs_in(source(line))

    assert bug.line == 3
    assert bug.planted(source(line)) == source(planted)


def test_a_line_gets_one_bug_and_a_plain_line_gets_none() -> None:
    [bug] = bugs_in(b"name = 1\nif a == b: raise ValueError\n")

    assert (bug.line, bug.what) == (2, "removed raise")


def test_only_new_and_changed_lines_count() -> None:
    diff = """\
--- a/server/suro/one.py
+++ b/server/suro/one.py
@@ -3 +3,2 @@ def work():
-old
+new
+more
@@ -9,2 +10,0 @@
-gone
-gone
--- /dev/null
+++ b/server/suro/two.py
@@ -0,0 +1 @@
+first
"""

    assert changed_lines(diff) == {"server/suro/one.py": {3, 4}, "server/suro/two.py": {1}}


SOURCE = b"ready = a == b\n"
[BUG] = bugs_in(SOURCE)


@pytest.fixture
def file(tmp_path: Path) -> Path:
    path = tmp_path / "one.py"
    path.write_bytes(SOURCE)
    return path


def failures(monkeypatch: pytest.MonkeyPatch, *results: str | None) -> Iterator[str | None]:
    """Each run of the tests gives the next result."""
    left = iter(results)
    monkeypatch.setattr(plant_bugs, "failure", lambda tests: next(left))
    return left


@pytest.mark.parametrize(
    ("results", "test"),
    [
        # The closest tests catch it.
        (["near"], "near"),
        ([None, None], None),
        # Another test catches it: it fails once more with the bug, and passes without it.
        ([None, "far", "far", None], "far"),
    ],
)
def test_a_bug_is_caught_by_the_test_that_fails_only_with_it(
    file: Path, monkeypatch: pytest.MonkeyPatch, results: list[str | None], test: str | None
) -> None:
    left = failures(monkeypatch, *results)

    assert caught_by(file, BUG, ["near"]) == test
    assert (list(left), file.read_bytes()) == ([], SOURCE)


@pytest.mark.parametrize("results", [[None, "far", None], [None, "far", "far", "far"]])
def test_a_test_that_fails_without_the_bug_or_only_once_gives_no_result(
    file: Path, monkeypatch: pytest.MonkeyPatch, results: list[str | None]
) -> None:
    failures(monkeypatch, *results)

    with pytest.raises(NoResult, match="far"):
        caught_by(file, BUG, ["near"])
    assert file.read_bytes() == SOURCE


@pytest.fixture
def copy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A copy with its own small tests, that needs no database."""
    monkeypatch.setattr(plant_bugs, "COPY", tmp_path)
    (tmp_path / "server").mkdir()
    return tmp_path / "server"


def test_a_failure_names_the_test_and_not_a_line_of_the_log(copy: Path) -> None:
    (copy / "test_one.py").write_text(
        "import logging\n\ndef test_a():\n    logging.error('It failed.')\n    assert 1 == 2\n"
    )

    assert failure(["test_one.py"]) == "test_one.py::test_a"


def test_a_run_that_starts_no_test_gives_no_result(copy: Path) -> None:
    with pytest.raises(NoResult):
        failure(["no_such_test.py"])
