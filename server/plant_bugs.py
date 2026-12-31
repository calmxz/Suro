"""Plants small bugs in the lines of server/suro that a branch changed, and lists the ones that no test catches.

    uv run plant_bugs.py --count 5 tests/gap tests/quiz

Run it when the owner asks for it. It works on a copy of the last commit, so commit first. For each
bug, it runs the tests that you name, and then all behavior tests if those pass. It uses the test
databases, so run no other test meanwhile, or give one of the two its own SURO_TEST_SLOT.

A bug that is not caught is a claim: some change nothing, such as a removed flush before a commit.
Prove it with a test that passes on the real code, and fails with the bug. "NO RESULT" says nothing
about the bug: read the reason after it.
"""

import argparse
import ast
import os
import random
import re
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).parent.parent
COPY = ROOT / ".claude" / "worktrees" / "plant-bugs"
# A bug can make a test wait forever. All behavior tests take about 4 minutes.
LONGEST_RUN = 900
HANGS = f"a test that did not end in {LONGEST_RUN} s"
OPPOSITES: dict[type[ast.cmpop], str] = {
    ast.Eq: "!=",
    ast.NotEq: "==",
    ast.Lt: "<=",
    ast.LtE: "<",
    ast.Gt: ">=",
    ast.GtE: ">",
    ast.Is: "is not",
    ast.IsNot: "is",
    ast.In: "not in",
    ast.NotIn: "in",
}


class NoResult(Exception):
    """The run of the tests does not show whether they catch the bug."""


@dataclass(frozen=True)
class Bug:
    line: int
    last_line: int
    what: str
    # The bytes that the new text replaces.
    start: int
    end: int
    new: str

    def planted(self, source: bytes) -> bytes:
        return source[: self.start] + self.new.encode() + source[self.end :]


def bugs_in(source: bytes) -> list[Bug]:
    """At most one bug for each line. A removed statement goes before a changed condition."""
    starts = [0]
    for line in source.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))

    def span(node: ast.expr | ast.stmt) -> tuple[int, int]:
        end_line, end = node.end_lineno or node.lineno, node.end_col_offset or 0
        return starts[node.lineno - 1] + node.col_offset, starts[end_line - 1] + end

    def text(node: ast.expr) -> str:
        return source[slice(*span(node))].decode()

    def changes() -> Iterator[tuple[ast.expr | ast.stmt, str, str]]:
        nodes = list(ast.walk(ast.parse(source)))
        for node in nodes:
            match node:
                case ast.Raise():
                    yield node, "removed raise", "pass"
                case ast.Expr(value=ast.Await() | ast.Call()):
                    yield node, "removed call", "pass"
                case ast.Assign(targets=[ast.Attribute()]):
                    yield node, "removed write", "pass"
        for node in nodes:
            match node:
                case ast.Compare(left=left, ops=[op], comparators=[right]) if type(op) in OPPOSITES:
                    new = f"(({text(left)}) {OPPOSITES[type(op)]} ({text(right)}))"
                    yield node, "changed comparison", new
                case ast.BoolOp(op=op, values=values):
                    word = " or " if isinstance(op, ast.And) else " and "
                    yield node, "swapped and/or", f"({word.join(f'({text(v)})' for v in values)})"
                case ast.UnaryOp(op=ast.Not(), operand=operand):
                    yield node, "removed not", f"({text(operand)})"
                case ast.Return(value=ast.Constant(value=bool() as value)):
                    yield node, "flipped return", f"return {not value}"

    found: dict[int, Bug] = {}
    for node, what, new in changes():
        last_line = node.end_lineno or node.lineno
        found.setdefault(node.lineno, Bug(node.lineno, last_line, what, *span(node), new))
    return [found[line] for line in sorted(found)]


def changed_lines(diff: str) -> dict[str, set[int]]:
    """The new and changed lines of each file, from a diff with no lines of context."""
    lines: dict[str, set[int]] = {}
    name = ""
    for line in diff.splitlines():
        if line.startswith("+++ "):
            name = line.removeprefix("+++ b/")
        elif match := re.match(r"@@ -\S+ \+(\d+)(?:,(\d+))? @@", line):
            first, count = int(match[1]), int(match[2] or 1)
            lines.setdefault(name, set()).update(range(first, first + count))
    return lines


def git(*arguments: str) -> str:
    command = ["git", *arguments]
    # The errors of git go to the screen.
    result = subprocess.run(
        command, check=False, cwd=ROOT, stdout=subprocess.PIPE, encoding="utf-8"
    )
    if result.returncode != 0:
        sys.exit(f"This failed: {' '.join(command)}")
    return result.stdout


def stop(process: subprocess.Popen[str]) -> None:
    if sys.platform == "win32":
        # A stop of uv alone leaves pytest and its workers running.
        command = ["taskkill", "/F", "/T", "/PID", str(process.pid)]
        subprocess.run(command, check=False, capture_output=True)
    process.kill()
    process.wait()


def failure(tests: list[str]) -> str | None:
    """The first test that fails in the copy, or HANGS. None: every test passes."""
    # The environment of this script is not the environment of the copy.
    environment = {name: value for name, value in os.environ.items() if name != "VIRTUAL_ENV"}
    process = subprocess.Popen(
        ["uv", "run", "pytest", "-x", "-q", *tests],
        cwd=COPY / "server",
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        errors="replace",
    )
    try:
        output, _ = process.communicate(timeout=LONGEST_RUN)
    except subprocess.TimeoutExpired:
        stop(process)
        return HANGS
    except BaseException:
        # Such as Ctrl+C. A test that still runs would keep the copy from being deleted.
        stop(process)
        raise
    if process.returncode == 0:
        return None
    # A line of the log has more than one space after "ERROR".
    if match := re.search(r"^(?:FAILED|ERROR) (\S.*?)(?: - .*)?$", output, re.MULTILINE):
        return match[1]
    raise NoResult((output.splitlines() or ["pytest printed nothing"])[-1])


def caught_by(path: Path, bug: Bug, tests: list[str]) -> str | None:
    """The test that fails because of the bug. None: every test passes with it."""
    source = path.read_bytes()
    try:
        path.write_bytes(bug.planted(source))
        if tests and (failed := failure(tests)) is not None:
            return failed
        failed = failure([])
        if failed is None or failed == HANGS:
            return failed
        # Nobody ran all tests without the bug, so this one can fail for another reason.
        fails_again = failure([failed]) is not None
        path.write_bytes(source)
        if not fails_again or failure([failed]) is not None:
            raise NoResult(f"{failed} failed, and not because of the bug")
        return failed
    finally:
        path.write_bytes(source)


def plant(places: list[tuple[str, Bug]], tests: list[str]) -> str:
    """Tries each bug, prints what happened, and returns the counts."""
    if tests and (failed := failure(tests)) is not None:
        sys.exit(f"With no bug, the tests must pass. This failed: {failed}")
    counts = Counter[str]()
    for name, bug in places:
        path = COPY / name
        old = " ".join(path.read_bytes()[bug.start : bug.end].decode().split())
        start = time.monotonic()
        try:
            test = caught_by(path, bug, tests)
            result, detail = ("NOT CAUGHT", "") if test is None else ("caught", f" by {test}")
        except NoResult as error:
            result, detail = "NO RESULT", f": {error}"
        counts[result] += 1
        print(f"\n{name}:{bug.line}  {bug.what}, {time.monotonic() - start:.0f} s")
        print(f"  {old}  ->  {bug.new}\n  {result}{detail}", flush=True)
    return ", ".join(f"{count} {result}" for result, count in counts.items())


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("tests", nargs="*", help="the closest tests, such as tests/gap")
    parser.add_argument("--count", type=int, default=5, help="the most bugs to plant")
    parser.add_argument("--base", default="origin/main", help="the branch to compare with")
    options = parser.parse_args()

    diff = git("diff", "--unified=0", "--no-color", f"{options.base}...HEAD", "--", "server/suro")
    if COPY.exists():
        sys.exit(f"{COPY} exists. If no other run uses it, delete it, and run git worktree prune.")
    git("worktree", "add", "--detach", str(COPY), "HEAD")
    try:
        places = [
            (name, bug)
            for name, lines in changed_lines(diff).items()
            if name.endswith(".py")
            for bug in bugs_in((COPY / name).read_bytes())
            if not lines.isdisjoint(range(bug.line, bug.last_line + 1))
        ]
        chosen = random.sample(places, min(options.count, len(places)))
        print(
            f"The changed lines can hold {len(places)} bugs. It plants {len(chosen)}.", flush=True
        )
        counts = plant(chosen, options.tests) if chosen else "Nothing to plant"
    finally:
        git("worktree", "remove", "--force", str(COPY))
    print(f"\n{counts}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
