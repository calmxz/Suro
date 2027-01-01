"""Prints the parts of the check that a change needs: python3 ci_parts.py <the commit before it>

CI runs each part on its own computer: see check.py and ADR 0018. The computer that runs this
script has an older Python and no packages, so it uses only the standard library.
"""

import ast
import json
import re
import subprocess
import sys


def shards(kind: str, count: int) -> list[str]:
    """Every shard of these tests. A shard that is missing here runs nowhere."""
    return [f"{kind}-{number}-of-{count}" for number in range(1, count + 1)]


SERVER = [*shards("server", 4), "server-orders"]
BROWSER = [*shards("browser", 5), "orders"]
# The format, lint, and type checks run on every change, because they read each file.
ALWAYS = ["rest"]

# No server test and no browser test reads these files. "rest" has the tests of the folder ocr/.
ONLY_REST = re.compile(r"(docs|prototypes|ocr)/|[^/]+\.md$")
# The server tests do not read the learner app. The browser tests use the real server.
LEARNER_APP = re.compile(r"web/")


def without_comment_lines(code: str) -> str:
    """The code without the lines that are only a comment, as far as this can tell.

    A template text or a block comment over several lines can hold a line that starts with "//", and
    so can JSX, where the lint refuses it. From the first place that could start one, every line
    stays.
    """
    kept: list[str] = []
    sure = True
    for line in code.splitlines():
        if sure and line.lstrip().startswith("//"):
            continue
        kept.append(line)
        rest = re.sub(r"/\*.*?\*/", "", line)
        sure = sure and "`" not in rest and "/*" not in rest and not rest.endswith("\\")
    return "\n".join(kept)


def only_comments_differ(name: str, before: str, after: str) -> bool:
    """Whether the two versions of a file run in the same way. When not sure, it says no."""
    if name.endswith(".py"):
        try:
            return ast.dump(ast.parse(before)) == ast.dump(ast.parse(after))
        except SyntaxError:  # Also code that is too new for the Python of this script.
            return False
    if name.endswith((".ts", ".tsx")):
        return without_comment_lines(before) == without_comment_lines(after)
    return False


def parts_for(changed: list[str]) -> list[str]:
    """The parts for these files. A file that no rule names needs every part."""
    tested = [name for name in changed if not ONLY_REST.match(name)]
    if not tested:
        return ALWAYS
    if all(LEARNER_APP.match(name) for name in tested):
        return ALWAYS + BROWSER
    return ALWAYS + SERVER + BROWSER


def git(*arguments: str) -> str:
    done = subprocess.run(["git", *arguments], check=True, capture_output=True, encoding="utf-8")
    return done.stdout


def changed_files(base: str) -> list[str]:
    """The files that differ from `base`, without the ones where only comments differ."""
    # With --no-renames, code that moves into docs/ still counts as a change of code.
    listing = git("diff", "--name-status", "--no-renames", "-z", base, "HEAD").split("\0")[:-1]
    changed = list(zip(listing[::2], listing[1::2], strict=True))
    return [
        name
        for status, name in changed
        # Only code is read here, because an image is no text.
        if status != "M"
        or not name.endswith((".py", ".ts", ".tsx"))
        or not only_comments_differ(
            name, git("show", f"{base}:{name}"), git("show", f"HEAD:{name}")
        )
    ]


if __name__ == "__main__":
    print(json.dumps(parts_for(changed_files(sys.argv[1]))))
