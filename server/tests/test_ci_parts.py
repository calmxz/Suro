import subprocess
from pathlib import Path

import pytest

import ci_parts
from ci_parts import ALWAYS, BROWSER, SERVER

ALL = ALWAYS + SERVER + BROWSER


@pytest.mark.parametrize(
    ("changed", "parts"),
    [
        (["README.md", "docs/adr/0018.md", "prototypes/a/run.py"], ALWAYS),
        (["ocr/service.py"], ALWAYS),
        (["web/src/App.tsx", "docs/a.md"], ALWAYS + BROWSER),
        (["server/suro/app.py"], ALL),
        (["web/src/App.tsx", "server/tests/test_start.py"], ALL),
        (["check.py"], ALL),
        ([".github/workflows/check.yml"], ALL),
        (["server/notes.md"], ALL),
        ([], ALWAYS),
    ],
)
def test_a_change_runs_each_part_that_it_can_affect(changed: list[str], parts: list[str]) -> None:
    assert ci_parts.parts_for(changed) == parts


@pytest.mark.parametrize(
    ("name", "before", "after", "same"),
    [
        ("a.py", "x = 1\n", "# Why.\nx = 1  # one\n", True),
        ("a.py", "x = '# a'\n", "x = '# b'\n", False),
        ("a.py", 'def f():\n    """A."""\n', 'def f():\n    """B."""\n', False),
        ("a.py", "x = 1\n", "x = (\n", False),
        ("a.ts", "const x = 1;\n", "// Why.\nconst x = 1;\n", True),
        ("a.ts", "const x = 1;\n", "const x = 2; // Why.\n", False),
        ("a.tsx", "const x = `\n// a\n`;\n", "const x = `\n// b\n`;\n", False),
        # An odd backtick in a comment, a nested template, and the ends of a block comment.
        ("a.ts", "// it`s\nf(`\n// a\n`);\n", "// it`s\nf(`\n// b\n`);\n", False),
        ("a.ts", "// a\n/** One. */\nf();\n", "// b\n/** One. */\nf();\n", True),
        ("a.ts", "/*\n// */ f(1);\n", "/*\n// */ f(2);\n", False),
        (
            "a.ts",
            "const t = '`';\nf(`${t}\n// a\n`);\n",
            "const t = '`';\nf(`${t}\n// b\n`);\n",
            False,
        ),
        ("a.ts", "f(`${g(`\n// a\n`)}`);\n", "f(`${g(`\n// b\n`)}`);\n", False),
        ("a.css", "a {}\n", "/* Why. */\na {}\n", False),
    ],
)
def test_only_a_change_of_comments_counts_as_no_change(
    name: str, before: str, after: str, same: bool
) -> None:
    assert ci_parts.only_comments_differ(name, before, after) is same


def test_ci_runs_each_shard_of_the_tests() -> None:
    shards = [part.rsplit("-", 3) for part in ALL if "-of-" in part]
    for kind in ("server", "browser"):
        numbers = [(int(n), int(count)) for name, n, _, count in shards if name == kind]
        assert numbers == [(n, len(numbers)) for n in range(1, len(numbers) + 1)]
        assert numbers
    assert {"rest", "orders", "server-orders"} <= set(ALL)


def test_the_parts_come_from_the_files_that_differ_in_git(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)

    def commit(files: dict[str, str | None]) -> None:
        for name, content in files.items():
            file = tmp_path / name
            file.parent.mkdir(parents=True, exist_ok=True)
            if content is None:
                file.unlink()
            else:
                file.write_text(content, encoding="utf-8")
        who = [
            "-c",
            "user.name=test",
            "-c",
            "user.email=test@example.com",
            "-c",
            "commit.gpgsign=false",
        ]
        for arguments in (["add", "-A"], [*who, "commit", "-q", "-m", "change"]):
            subprocess.run(["git", *arguments], check=True)

    def parts() -> list[str]:
        return ci_parts.parts_for(ci_parts.changed_files("HEAD~1"))

    subprocess.run(["git", "init", "-q"], check=True)
    commit({"server/a.py": "x = 1\n", "web/a.ts": "let x = 1;\n"})
    commit({"server/a.py": "# Why.\nx = 1\n"})
    assert parts() == ALWAYS
    commit({"server/a.py": "# Why it is so.\nx = 1\n", "web/a.ts": "let x = 2;\n"})
    assert parts() == ALWAYS + BROWSER
    image = tmp_path / "docs/a.png"
    image.parent.mkdir()
    image.write_bytes(b"\x89PNG one")
    commit({})
    image.write_bytes(b"\x89PNG two")
    commit({})
    assert parts() == ALWAYS
    # The code moves into a folder that no test reads, and the server loses it.
    commit({"server/a.py": None, "docs/a.py": "# Why it is so.\nx = 1\n"})
    assert parts() == ALL
