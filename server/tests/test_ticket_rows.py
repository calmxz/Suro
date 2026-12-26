"""The rows of ticket_rows.py, from made-up logs in the format that Claude Code writes."""

import json
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest

import ticket_rows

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
        self.logs = self.projects / re.sub(r"[^A-Za-z0-9]", "-", str(self.root))
        self.root.mkdir()
        self.logs.mkdir(parents=True)
        self.git("init", "--quiet", "--initial-branch=main")
        self.commit("chore: start", {"app.py": "one\ntwo\n"})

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

    def run(self, *arguments: str) -> int:
        return ticket_rows.main(list(arguments), root=self.root, projects=self.projects)

    @property
    def rows(self) -> dict[str, Any]:
        file = self.root / "docs" / "local" / "ticket-rows.json"
        return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}


@pytest.fixture
def computer(tmp_path: Path) -> Computer:
    return Computer(tmp_path)


def test_add_counts_the_session_and_its_subagent(computer: Computer) -> None:
    computer.log(
        "aaaa",
        {"type": "a-new-kind-of-record", "value": 1},
        owner(0, "<command-message>implement</command-message>"),
        # Two records of one reply, which has its usage in both.
        reply(1, "m1", {"type": "text", "text": "I start."}),
        reply(1, "m1", call("t1", command="uv run check.py")),
        result(3, "t1", "[ERROR] Failed: Python lint."),
        reply(4, "m2"),
        # The owner is away for 10 minutes.
        owner(14, "go on"),
        reply(15, "m3", call("q", "AskUserQuestion")),
        # The owner answers after 5 minutes.
        result(20, "q", "yes"),
        reply(21, "m4", call("t2", command="uv run check.py", run_in_background=True)),
        result(21, "t2", "Command running in background with ID: b1."),
        reply(21, "m5"),
        notification(25, "t2", 'Background command "Check" completed (exit code 0)'),
        reply(26, "m6", effort="medium"),
        # The owner is away while a subagent works for 3 minutes.
        owner(40, "thanks"),
    )
    computer.log(
        "aaaa/subagents/agent-1",
        # A copy of an older message. The agent did not work yet.
        {"type": "attachment", "timestamp": at(5), "attachment": {"type": "queued_command"}},
        owner(26, "Review it.", origin=None, isSidechain=True),
        reply(29, "s1", model="model-b"),
    )

    assert computer.run("add", "7") == 0

    row = computer.rows["7"]
    assert row["models"] == ["model-a high", "model-a medium", "model-b high"]
    assert (row["input"], row["cache_writes"]) == (7, 140)
    assert (row["cache_reads"], row["output"]) == (2100, 28000)
    # 0 to 4, 14 to 15, 20 to 26, and the subagent from 26 to 29.
    assert row["worked_minutes"] == 14
    assert row["owner_messages"] == 2
    assert (row["checks"], row["failed_checks"]) == (2, 1)


@pytest.mark.parametrize(
    "unknown",
    [
        "not JSON",
        json.dumps({"type": "assistant", "timestamp": at(2), "message": {"id": "m2"}}),
        json.dumps({**reply(2, "m2"), "type": "answer"}),
        json.dumps(owner(2, "who wrote this?", origin=None)),
    ],
    ids=["no JSON", "no usage", "another type for a reply", "no sender"],
)
def test_a_line_in_an_unknown_format_is_named_and_no_row_is_written(
    computer: Computer, capsys: pytest.CaptureFixture[str], unknown: str
) -> None:
    computer.log("aaaa", reply(1, "m1"), unknown)

    assert computer.run("add", "7") == 1

    assert "aaaa.jsonl, line 2" in capsys.readouterr().err
    assert computer.rows == {}


def test_a_last_line_that_is_still_being_written_is_left_out(computer: Computer) -> None:
    file = computer.log("aaaa", reply(1, "m1"))
    with file.open("a", encoding="utf-8") as log:
        log.write('{"type": "assist')

    assert computer.run("add", "7") == 0

    assert computer.rows["7"]["output"] == 4000


def test_commands_notifications_and_harness_text_are_no_messages_of_the_owner(
    computer: Computer,
) -> None:
    typed_mid_turn = {
        "type": "attachment",
        "timestamp": at(2),
        "attachment": {
            "type": "queued_command",
            "prompt": "also this",
            "origin": {"kind": "human"},
        },
    }
    computer.log(
        "aaaa",
        owner(0, "/code-review medium"),
        owner(0, "<command-name>/effort</command-name>", origin=None),
        owner(0, "The text of a skill", origin=None, isMeta=True),
        reply(1, "m1"),
        typed_mid_turn,
        owner(2, "[Request interrupted by user]", origin=None),
    )

    computer.run("add", "7")

    assert computer.rows["7"]["owner_messages"] == 1


def test_a_check_counts_only_when_it_ran_whole(computer: Computer) -> None:
    computer.log(
        "aaaa",
        reply(1, "m1", call("t1", command="uv run check.py --part quick")),
        result(1, "t1", "[OK] All 7 steps passed."),
        reply(2, "m2", call("t2", command="git commit -m 'run uv run check.py'")),
        result(2, "t2", "done"),
        reply(3, "m3", call("t3", command="uv run check.py | tail")),
        {**result(3, "t3", "Make it the whole command", error=True), "toolDenialKind": "hook"},
        reply(4, "m4", call("t4", command="uv run check.py")),
        result(4, "t4", "Exit code 2\nNo such file", error=True),
        reply(5, "m5", call("t5", "PowerShell", command="uv run check.py")),
        result(5, "t5", "a long output\n[OK] All 11 steps passed."),
    )

    computer.run("add", "7")

    assert (computer.rows["7"]["checks"], computer.rows["7"]["failed_checks"]) == (1, 0)


def test_the_failed_checks_stay_empty_when_a_result_is_not_in_the_log(
    computer: Computer, capsys: pytest.CaptureFixture[str]
) -> None:
    computer.log(
        "aaaa",
        # The exit code is the one of tail.
        reply(1, "m1", call("t1", command="uv run check.py | tail", run_in_background=True)),
        result(1, "t1", "Command running in background with ID: b1."),
        notification(5, "t1", "completed (exit code 0)"),
    )

    computer.run("add", "7")

    assert (computer.rows["7"]["checks"], computer.rows["7"]["failed_checks"]) == (1, None)
    assert "result of a full check" in capsys.readouterr().out


def test_the_branch_must_hold_the_whole_number_of_the_ticket(
    computer: Computer, capsys: pytest.CaptureFixture[str]
) -> None:
    computer.log("aaaa", {**reply(1, "m1"), "gitBranch": "77-another"})

    assert computer.run("add", "7") == 1
    assert "--sessions" in capsys.readouterr().err
    assert computer.run("add", "7", "--sessions", "aa") == 0
    assert computer.rows["7"]["output"] == 4000


def test_a_session_that_left_the_branch_before_the_first_reply_does_not_count(
    computer: Computer,
) -> None:
    computer.log("aaaa", reply(1, "m1"))
    computer.log("bbbb", owner(2, "/clear"), {**reply(3, "m2"), "gitBranch": "8-the-next"})

    computer.run("add", "7")

    assert computer.rows["7"]["sessions"] == 1


def test_add_names_the_other_branches_of_a_session(
    computer: Computer, capsys: pytest.CaptureFixture[str]
) -> None:
    computer.log("aaaa", reply(1, "m1"), {**reply(2, "m2"), "gitBranch": "8-the-next"})

    computer.run("add", "7")

    assert "8-the-next" in capsys.readouterr().out


def test_the_lines_leave_out_generated_files_and_documents(computer: Computer) -> None:
    computer.log("aaaa", reply(1, "m1"))
    computer.git("switch", "--quiet", "--create", BRANCH)
    computer.commit(
        "feat: work",
        {"app.py": "one\n2\n3\n", "api.gen.ts": "x\n", "README.md": "x\n", "uv.lock": "x\n"},
    )

    computer.run("add", "7")
    assert (computer.rows["7"]["added"], computer.rows["7"]["removed"]) == (2, 1)

    # After the merge, the commit on main names the ticket.
    computer.git("switch", "--quiet", "main")
    computer.commit("feat: work (#7) (#9)", {"app.py": "one\n2\n3\n4\n"})
    computer.commit("feat: other (#77) (#78)", {"app.py": ""})
    computer.run("add", "7")
    assert (computer.rows["7"]["added"], computer.rows["7"]["removed"]) == (3, 1)


def test_a_value_that_nobody_gave_is_empty_and_a_given_one_stays(
    computer: Computer, capsys: pytest.CaptureFixture[str]
) -> None:
    file = computer.log("aaaa", reply(1, "m1"))
    computer.run("add", "7", "--finding", "code-review=0", "--finding", "security-review=2")
    row = computer.rows["7"]
    assert row["findings"] == {"code-review": 0, "security-review": 2}
    # No commit names the ticket, and the repo is on main.
    assert (row["after_merge"], row["corrections"], row["added"]) == (None, None, None)

    # Claude Code deletes old logs, and a fault can show up after that.
    file.unlink()
    capsys.readouterr()
    assert computer.run("add", "7", "--after-merge", "1") == 0
    assert "logs" in capsys.readouterr().out
    assert computer.rows["7"] == {**row, "after_merge": 1}


def test_show_prints_the_rows_oldest_first(
    computer: Computer, capsys: pytest.CaptureFixture[str]
) -> None:
    computer.log("bbbb", {**reply(30, "m2"), "gitBranch": "5-later"})
    computer.log("aaaa", reply(1, "m1"))
    computer.run("add", "5", "--finding", "code-review=3")
    computer.run("add", "7")
    capsys.readouterr()

    assert computer.run("show") == 0

    header, *lines = capsys.readouterr().out.splitlines()
    assert header.startswith("ticket")
    assert [text.split()[0] for text in lines] == ["7", "5"]
    assert "code-review 3" in lines[1]
    # The empty values show as a dash, and not as 0.
    assert lines[0].split()[-3:] == ["-", "-", "-"]
