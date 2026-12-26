"""The rows of ticket_rows.py: which sessions and lines count, and which values stay."""

from pathlib import Path

import pytest

from tests.claude_log_support import BRANCH, Computer, owner, reply


@pytest.fixture
def computer(tmp_path: Path) -> Computer:
    return Computer(tmp_path)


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
    assert (row["after_merge"], row["corrections"], row["added"]) == (None, None, None)

    # Claude Code deletes old logs, and a fault can show up after that.
    file.unlink()
    capsys.readouterr()
    assert computer.run("add", "7", "--after-merge", "1") == 0
    assert "logs" in capsys.readouterr().out
    assert computer.rows["7"] == {**row, "after_merge": 1}

    computer.run("add", "7", "--corrections", "2")
    computer.run("add", "7", "--finding", "simplify=1")
    row = computer.rows["7"]
    assert (row["after_merge"], row["corrections"]) == (1, 2)
    assert row["findings"] == {"code-review": 0, "security-review": 2, "simplify": 1}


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
    computer.run("add", "7", "--after-merge", "1")

    assert "logs of 1 sessions are gone" in capsys.readouterr().out
    assert computer.rows["7"]["output"] == 8000


def test_a_new_add_keeps_the_sessions_that_were_named(computer: Computer) -> None:
    computer.log("aaaa", reply(1, "m1"))
    computer.log("bbbb", {**reply(3, "m2"), "gitBranch": "main"})
    computer.run("add", "7", "--sessions", "aa", "bb")
    assert computer.rows["7"]["output"] == 8000

    computer.run("add", "7", "--after-merge", "1")

    assert computer.rows["7"]["output"] == 8000


def test_add_does_not_call_the_logs_of_named_sessions_gone_when_they_exist(
    computer: Computer, capsys: pytest.CaptureFixture[str]
) -> None:
    computer.log("aaaa", {**reply(1, "m1"), "gitBranch": "main"})
    computer.run("add", "7", "--sessions", "aa")

    capsys.readouterr()
    computer.run("add", "7", "--after-merge", "1")

    assert "logs are gone" not in capsys.readouterr().out


def test_the_lines_stay_when_git_does_not_show_them(computer: Computer) -> None:
    computer.log("aaaa", reply(1, "m1"))
    computer.git("switch", "--quiet", "--create", BRANCH)
    computer.commit("feat: work", {"app.py": "one\n"})
    computer.run("add", "7")
    computer.git("switch", "--quiet", "main")

    computer.run("add", "7", "--after-merge", "1")

    assert (computer.rows["7"]["added"], computer.rows["7"]["removed"]) == (0, 1)
