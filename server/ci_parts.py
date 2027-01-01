"""Prints the parts of the check that a change needs: python3 ci_parts.py <the commit before it>

CI runs each part on its own computer: see check.py and ADR 0018. The computer that runs this
script has an older Python and no packages, so it uses only the standard library.
"""

import ast
import json
import re
import subprocess
import sys

SERVER = [f"server-{n}-of-4" for n in range(1, 5)] + ["server-orders"]
SCREENS = [f"browser-{n}-of-5" for n in range(1, 6)] + ["orders"]
# The format, lint, and type checks run on every change, because they read each file.
ALWAYS = ["rest"]

# No server test and no browser test reads these files. The part "rest" tests the folder ocr/.
NO_TESTS = re.compile(r"(docs|prototypes|ocr)/|[^/]+\.md$")
# The server tests do not read the learner app. The browser tests use the real server.
LEARNER_APP = re.compile(r"web/")


def without_comment_lines(code: str) -> str | None:
    """The code with no line that is only a comment. None when a template text could hold one."""
    lines = code.splitlines()
    kept = []
    for place, line in enumerate(lines):
        if not line.lstrip().startswith("//"):
            kept.append(line)
        elif "\n".join(lines[:place]).count("`") % 2:
            return None
    return "\n".join(kept)


def only_comments_differ(name: str, before: str, after: str) -> bool:
    """Whether the two versions of a file run in the same way. When not sure, it says no."""
    if name.endswith(".py"):
        try:
            return ast.dump(ast.parse(before)) == ast.dump(ast.parse(after))
        except SyntaxError:  # Also code that is too new for the Python of this script.
            return False
    if name.endswith((".ts", ".tsx")):
        old = without_comment_lines(before)
        return old is not None and old == without_comment_lines(after)
    return False


def parts_for(changed: list[str]) -> list[str]:
    """The parts for these files. A file that no rule names needs every part."""
    if not changed:  # Without a list of files, nothing shows what is safe to skip.
        return ALWAYS + SERVER + SCREENS
    tested = [name for name in changed if not NO_TESTS.match(name)]
    if not tested:
        return ALWAYS
    if all(LEARNER_APP.match(name) for name in tested):
        return ALWAYS + SCREENS
    return ALWAYS + SERVER + SCREENS


def git(*arguments: str) -> str:
    done = subprocess.run(["git", *arguments], check=True, capture_output=True, encoding="utf-8")
    return done.stdout


def changed_files(base: str) -> list[str]:
    """The files that differ from `base`, without the ones where only comments differ."""
    # With --no-renames, code that moves into docs/ still counts as a change of code.
    listing = git("diff", "--name-status", "--no-renames", "-z", base, "HEAD").split("\0")[:-1]
    changed = list(zip(listing[::2], listing[1::2], strict=True))
    needed = [
        name
        for status, name in changed
        if status != "M"
        or not only_comments_differ(
            name, git("show", f"{base}:{name}"), git("show", f"HEAD:{name}")
        )
    ]
    # Only comments changed, so "rest" is enough, as for a document.
    return needed or [f"docs/{name}" for _, name in changed]


if __name__ == "__main__":
    print(json.dumps(parts_for(changed_files(sys.argv[1]))))
