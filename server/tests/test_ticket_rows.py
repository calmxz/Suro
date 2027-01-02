"""The rows of ticket_rows.py: which sessions and lines count, and which values stay."""

import contextlib
import errno
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

import ticket_rows
from tests.claude_log_support import BRANCH, Computer, call, owner, reply, result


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

    assert computer.rows["7"]["sessions"] == ["aaaa"]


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
    assert (row["corrections"], row["added"]) == (None, None)

    # Claude Code deletes old logs, and the owner can correct the agent after that.
    file.unlink()
    capsys.readouterr()
    assert computer.run("add", "7", "--corrections", "2") == 0
    assert "logs" in capsys.readouterr().out
    assert computer.rows["7"] == {**row, "corrections": 2}

    computer.run("add", "7", "--finding", "simplify=1")
    row = computer.rows["7"]
    assert row["corrections"] == 2
    assert row["findings"] == {"code-review": 0, "security-review": 2, "simplify": 1}


def test_add_refuses_a_name_that_is_no_review(
    computer: Computer, capsys: pytest.CaptureFixture[str]
) -> None:
    computer.log("aaaa", reply(1, "m1"))

    with pytest.raises(SystemExit):
        computer.run("add", "7", "--finding", "standards=0")

    assert "mattpocock-skills:code-review" in capsys.readouterr().err


def test_show_prints_the_rows_oldest_first(
    computer: Computer, capsys: pytest.CaptureFixture[str]
) -> None:
    for ticket, minute in (("5", 20), ("7", 30), ("6", 10)):
        computer.log(f"log-{ticket}", {**reply(minute, "m"), "gitBranch": f"{ticket}-a"})
        computer.run("add", ticket)
    computer.run("add", "6", "--finding", "code-review=3")
    capsys.readouterr()

    assert computer.run("show") == 0

    header, *lines = capsys.readouterr().out.splitlines()
    assert header.startswith("ticket")
    assert [text.split()[0] for text in lines] == ["6", "5", "7"]
    assert "code-review 3" in lines[0]
    # The empty values show as a dash, and not as 0.
    assert lines[1].split()[-3:] == ["-", "-", "-"]


def test_the_measured_values_stay_when_one_of_two_logs_is_gone(
    computer: Computer, capsys: pytest.CaptureFixture[str]
) -> None:
    # With this commit, no note about the lines appears.
    computer.commit("feat: work (#7)", {"app.py": "one\n"})
    file = computer.log("aaaa", reply(1, "m1"))
    computer.log("bbbb", reply(3, "m2"))
    computer.run("add", "7")
    assert computer.rows["7"]["output"] == 8000

    file.unlink()
    capsys.readouterr()
    computer.run("add", "7", "--corrections", "1")

    assert "logs of 1 sessions are gone" in capsys.readouterr().out
    assert computer.rows["7"]["output"] == 8000


def test_a_new_add_keeps_the_sessions_that_were_named(computer: Computer) -> None:
    computer.log("aaaa", reply(1, "m1"))
    computer.log("bbbb", {**reply(3, "m2"), "gitBranch": "main"})
    computer.run("add", "7", "--sessions", "aa", "bb")
    assert computer.rows["7"]["output"] == 8000

    computer.run("add", "7", "--corrections", "1")

    assert computer.rows["7"]["output"] == 8000


def test_add_does_not_call_the_logs_of_named_sessions_gone_when_they_exist(
    computer: Computer, capsys: pytest.CaptureFixture[str]
) -> None:
    computer.log("aaaa", {**reply(1, "m1"), "gitBranch": "main"})
    computer.run("add", "7", "--sessions", "aa")

    capsys.readouterr()
    computer.run("add", "7", "--corrections", "1")

    assert "are gone" not in capsys.readouterr().out


def test_the_lines_stay_when_git_does_not_show_them(computer: Computer) -> None:
    computer.log("aaaa", reply(1, "m1"))
    computer.git("switch", "--quiet", "--create", BRANCH)
    computer.commit("feat: work", {"app.py": "one\n"})
    computer.run("add", "7")
    computer.git("switch", "--quiet", "main")

    computer.run("add", "7", "--corrections", "1")

    assert (computer.rows["7"]["added"], computer.rows["7"]["removed"]) == (0, 1)


def test_a_run_from_a_worktree_makes_no_second_file_of_rows(computer: Computer) -> None:
    # The script finds its repo by its own location, so this test runs a copy of it.
    (computer.root / "server").mkdir()
    for name in ("ticket_rows.py", "claude_logs.py"):
        shutil.copy(Path(ticket_rows.__file__).with_name(name), computer.root / "server")
    computer.git("add", ".")
    computer.git("commit", "--quiet", "--message", "chore: add the script")
    worktree = computer.root / ".claude" / "worktrees" / "x"
    computer.git("worktree", "add", "--quiet", "-b", BRANCH, str(worktree))
    home = computer.projects.parent / "home"
    computer.projects = home / ".claude" / "projects"
    computer.logs = computer.projects / computer.logs.name
    computer.log("aaaa", reply(1, "m1"))
    computer.logs = computer.logs.with_name(f"{computer.logs.name}--claude-worktrees-x")
    computer.log("bbbb", reply(2, "m2"))

    subprocess.run(
        [sys.executable, "ticket_rows.py", "add", "7"],
        cwd=worktree / "server",
        env={**os.environ, "HOME": str(home), "USERPROFILE": str(home)},
        check=False,
    )

    assert not (worktree / ticket_rows.ROWS).exists()


def test_the_rows_stay_when_a_write_of_the_file_fails(
    computer: Computer, monkeypatch: pytest.MonkeyPatch
) -> None:
    computer.log("aaaa", reply(1, "m1"))
    computer.log("bbbb", {**reply(2, "m2"), "gitBranch": "8-the-next"})
    computer.run("add", "7")

    def write_a_part(file: Path, text: str, **_: Any) -> None:
        with file.open("w", encoding="utf-8") as out:
            out.write(text[: len(text) // 2])
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(Path, "write_text", write_a_part)
    with contextlib.suppress(OSError):
        computer.run("add", "8")

    assert computer.rows["7"]["output"] == 4000


def test_the_lines_of_a_commit_that_closes_the_ticket_in_its_body_count(
    computer: Computer,
) -> None:
    computer.log("aaaa", reply(1, "m1"))
    # The subject names only the pull request.
    computer.commit("perf: work (#9)\n\nCloses #7", {"app.py": "one\ntwo\nthree\n"})

    computer.run("add", "7")

    assert (computer.rows["7"]["added"], computer.rows["7"]["removed"]) == (1, 0)


def test_add_prints_no_empty_line_when_it_has_no_notes(
    computer: Computer, capsys: pytest.CaptureFixture[str]
) -> None:
    computer.log("aaaa", reply(1, "m1"))
    computer.commit("feat: work (#7)", {"app.py": "one\n"})

    computer.run("add", "7")

    assert "" not in capsys.readouterr().out.splitlines()


def test_add_says_when_the_branch_holds_more_work_than_main(
    computer: Computer, capsys: pytest.CaptureFixture[str]
) -> None:
    computer.log("aaaa", reply(1, "m1"))
    computer.commit("docs: plan (#7)", {"plan.md": "x\n"})
    computer.git("switch", "--quiet", "--create", BRANCH)
    work = {"app.py": "one\ntwo\nthree\n"}
    computer.commit("feat: work", work)

    computer.run("add", "7")
    assert f"Note: The work on {BRANCH}" in capsys.readouterr().out

    # After the merge, main holds the same work, also when the branch is still checked out.
    computer.git("switch", "--quiet", "main")
    computer.commit("feat: work (#7) (#9)", work)
    computer.git("switch", "--quiet", BRANCH)
    computer.run("add", "7")
    assert "Note:" not in capsys.readouterr().out
    assert computer.rows["7"]["added"] == 1


def test_the_checks_in_ci_count_with_those_on_this_computer(computer: Computer) -> None:
    computer.log(
        "aaaa",
        reply(1, "m1", call("t1", command="uv run check.py")),
        result(5, "t1", "[OK] All 9 checks passed."),
        {**reply(6, "m2"), "gitBranch": "8-the-next"},
    )
    computer.ci = {BRANCH: [True, False], "8-the-next": [False]}

    computer.run("add", "7")

    assert (computer.rows["7"]["checks"], computer.rows["7"]["failed_checks"]) == (3, 1)


def test_the_checks_stay_when_github_does_not_answer(
    computer: Computer, capsys: pytest.CaptureFixture[str]
) -> None:
    computer.log("aaaa", reply(1, "m1"))
    computer.ci = {BRANCH: [True, False]}
    computer.run("add", "7")
    computer.ci = None
    capsys.readouterr()

    assert computer.run("add", "7") == 0

    assert "GitHub does not answer." in capsys.readouterr().out
    assert (computer.rows["7"]["checks"], computer.rows["7"]["failed_checks"]) == (2, 1)
