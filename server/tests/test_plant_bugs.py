"""The bugs of plant_bugs.py: what it plants, and in which lines."""

import pytest

from plant_bugs import bugs_in, changed_lines


@pytest.mark.parametrize(
    ("line", "planted"),
    [
        ("raise ValueError(name)", "pass"),
        ("await db.flush()", "pass"),
        ("learner.step = None", "pass"),
        ("ready = count < limit", "ready = (count <= limit)"),
        ("ready = a and not b", "ready = ((a) or (not b))"),
        ("ready = not b", "ready = (b)"),
        ("return True", "return False"),
        # The place of a bug is counted in bytes, and this letter has two.
        ('ready = "é" == name', 'ready = ("é" != name)'),
    ],
)
@pytest.mark.parametrize("line_end", ["\n", "\r\n"])
def test_a_bug_changes_only_its_own_statement(line: str, planted: str, line_end: str) -> None:
    def source(middle: str) -> bytes:
        lines = ["async def work():", "    first = 1", f"    {middle}", "    last = 2", ""]
        return line_end.join(lines).encode()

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
