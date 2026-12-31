"""Plants small bugs in the lines that a branch changed, and lists the ones that no test catches.

    uv run plant_bugs.py --count 5 tests/gap tests/quiz

It works on a copy of the last commit, so commit first. For each bug, it runs the tests that you
name, and then all behavior tests if those pass. It uses the test databases, so run no other test
meanwhile, or give one of the two its own SURO_TEST_SLOT.

A bug that is not caught is a claim: some change nothing, such as a removed flush before a commit.
Prove it with a test that passes on the real code, and fails with the bug.
"""

import argparse
import ast
import os
import random
import re
import subprocess
import sys
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).parent.parent
COPY = ROOT / ".claude" / "worktrees" / "plant-bugs"
# A bug can make a test wait forever. All behavior tests take about 4 minutes.
LONGEST_RUN = 900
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


@dataclass(frozen=True)
class Bug:
    line: int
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
                    new = f"({text(left)} {OPPOSITES[type(op)]} {text(right)})"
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
        found.setdefault(node.lineno, Bug(node.lineno, what, *span(node), new))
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
    return subprocess.run(
        command, check=True, cwd=ROOT, stdout=subprocess.PIPE, encoding="utf-8"
    ).stdout


def failure(tests: list[str]) -> str | None:
    """The first test that fails in the copy. None: every test passes."""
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
        if sys.platform == "win32":
            # The workers of pytest are processes of their own.
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(process.pid)], check=False, capture_output=True
            )
        process.kill()
        process.communicate()
        return f"a test that did not end in {LONGEST_RUN} s"
    if process.returncode == 0:
        return None
    lines = output.splitlines()
    failed = [line for line in lines if line.startswith(("FAILED", "ERROR"))]
    return (failed or lines[-1:] or ["no output"])[0]


def plant(places: list[tuple[str, Bug]], tests: list[str]) -> int:
    """Tries each bug, and returns how many no test caught."""
    if (failed := failure(tests)) is not None:
        sys.exit(f"With no bug, the tests must pass. This failed: {failed}")
    missed = 0
    for name, bug in places:
        path = COPY / name
        source = path.read_bytes()
        start = time.monotonic()
        path.write_bytes(bug.planted(source))
        try:
            caught_by = failure(tests) or (failure([]) if tests else None)
        finally:
            path.write_bytes(source)
        missed += caught_by is None
        old = " ".join(source[bug.start : bug.end].decode().split())
        print(f"\n{name}:{bug.line}  {bug.what}, {time.monotonic() - start:.0f} s")
        print(f"  {old}  ->  {bug.new}")
        print(f"  {'NOT CAUGHT' if caught_by is None else f'caught by {caught_by}'}", flush=True)
    return missed


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("tests", nargs="*", help="the closest tests, such as tests/gap")
    parser.add_argument("--count", type=int, default=5, help="the most bugs to plant")
    parser.add_argument("--base", default="origin/main", help="the branch to compare with")
    options = parser.parse_args()

    diff = git("diff", "--unified=0", "--no-color", f"{options.base}...HEAD", "--", "server/suro")
    git("worktree", "add", "--detach", str(COPY), "HEAD")
    try:
        places = [
            (name, bug)
            for name, lines in changed_lines(diff).items()
            if name.endswith(".py")
            for bug in bugs_in((COPY / name).read_bytes())
            if bug.line in lines
        ]
        chosen = random.sample(places, min(options.count, len(places)))
        print(f"{len(places)} changed lines can hold a bug. It plants {len(chosen)}.", flush=True)
        missed = plant(chosen, options.tests) if chosen else 0
    finally:
        git("worktree", "remove", "--force", str(COPY))
    print(f"\n{missed} of {len(chosen)} bugs were not caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
