"""Made-up session logs in the format that Claude Code writes, for the tests of ticket_rows.py."""

import json
import re
import subprocess
from pathlib import Path
from typing import Any

import ticket_rows
from claude_logs import Problem

BRANCH = "7-a-ticket"


def at(minute: float) -> str:
    return f"2026-12-01T10:{int(minute):02}:{round(minute % 1 * 60):02}.000Z"


def line(kind: str, minute: float, message: dict[str, Any], **fields: Any) -> dict[str, Any]:
    return {
        "type": kind,
        "timestamp": at(minute),
        "gitBranch": BRANCH,
        "message": message,
        **fields,
    }


def owner(minute: float, text: str, **fields: Any) -> dict[str, Any]:
    fields = {"origin": {"kind": "human"}, **fields}
    return line("user", minute, {"role": "user", "content": text}, **fields)


def reply(
    minute: float, id: str, *blocks: dict[str, Any], effort: str = "high", model: str = "model-a"
) -> dict[str, Any]:
    usage = {
        "input_tokens": 1,
        "cache_creation_input_tokens": 20,
        "cache_read_input_tokens": 300,
        "output_tokens": 4000,
    }
    message = {"id": id, "model": model, "usage": usage, "content": list(blocks)}
    return line("assistant", minute, message, effort=effort)


def call(id: str, name: str = "Bash", **arguments: Any) -> dict[str, Any]:
    return {"type": "tool_use", "id": id, "name": name, "input": arguments}


def result(minute: float, id: str, text: str, *, error: bool = False) -> dict[str, Any]:
    block = {"type": "tool_result", "tool_use_id": id, "content": text, "is_error": error}
    return line("user", minute, {"role": "user", "content": [block]}, toolUseResult={})


def notification(minute: float, id: str, summary: str) -> dict[str, Any]:
    text = (
        f"<task-notification><tool-use-id>{id}</tool-use-id>"
        f"<status>completed</status><summary>{summary}</summary></task-notification>"
    )
    return owner(minute, text, origin={"kind": "task-notification"})


class Computer:
    """A repo and a folder of logs."""

    def __init__(self, folder: Path) -> None:
        self.root = folder / "repo"
        self.projects = folder / "projects"
        # Whether each full check in CI passed, for each branch. None: GitHub does not answer.
        self.ci: dict[str, list[bool]] | None = {}
        self.logs = self.projects / re.sub(r"[^A-Za-z0-9]", "-", str(self.root))
        self.root.mkdir()
        self.logs.mkdir(parents=True)
        self.git("init", "--quiet", "--initial-branch=main")
        self.commit("chore: start", {"app.py": "one\ntwo\n", ".gitignore": "docs/local/\n"})

    def git(self, *arguments: str) -> None:
        name = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
        subprocess.run(["git", *name, *arguments], cwd=self.root, check=True, capture_output=True)

    def commit(self, subject: str, files: dict[str, str]) -> None:
        for name, text in files.items():
            (self.root / name).write_text(text, encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "--quiet", "--message", subject)

    def log(self, name: str, *records: dict[str, Any] | str) -> Path:
        file = self.logs / f"{name}.jsonl"
        file.parent.mkdir(parents=True, exist_ok=True)
        lines = [record if isinstance(record, str) else json.dumps(record) for record in records]
        file.write_text("".join(f"{text}\n" for text in lines), encoding="utf-8")
        return file

    def checks_in_ci(self, root: Path, branch: str) -> list[bool]:
        assert root == self.root
        if self.ci is None:
            raise Problem("GitHub does not answer.")
        return self.ci.get(branch, [])

    def run(self, *arguments: str) -> int:
        return ticket_rows.main(
            list(arguments),
            root=self.root,
            projects=self.projects,
            checks_in_ci=self.checks_in_ci,
        )

    @property
    def rows(self) -> dict[str, Any]:
        file = self.root / "docs" / "local" / "ticket-rows.json"
        return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
