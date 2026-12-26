"""What ticket_rows.py counts in the session logs of Claude Code."""

import json
from typing import Any

import pytest

import claude_logs
from tests.claude_log_support import Computer, at, call, notification, owner, reply, result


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
        {
            "type": "attachment",
            "timestamp": at(5),
            "attachment": {"type": "queued_command", "prompt": "go"},
        },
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
        notification(2, "t1", "completed (exit code 0)"),
        owner(2, "yes, go on", promptSource="suggestion_accepted"),
        owner(2, "[Request interrupted by user]", origin=None),
    )

    computer.run("add", "7")

    assert computer.rows["7"]["owner_messages"] == 1


def test_a_check_counts_only_when_it_ran_whole(computer: Computer) -> None:
    computer.log(
        "aaaa",
        reply(1, "m1", call("t1", command="uv run check.py --part quick")),
        result(1, "t1", "[OK] All 7 steps passed."),
        reply(2, "m2", call("t2", command="git commit -m 'one\nuv run check.py'")),
        result(2, "t2", "done"),
        reply(2, "h", call("t6", command="cat > a <<'E'\nuv run check.py\nE\nls")),
        result(2, "t6", "done"),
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


def test_the_tokens_of_the_advisor_count(computer: Computer) -> None:
    def usage(kind: str, *tokens: int, **fields: str) -> dict[str, Any]:
        return {
            "type": kind,
            **dict(zip(claude_logs.TOKENS.values(), tokens, strict=True)),
            **fields,
        }

    advised = reply(1, "m1")
    # The top level of the usage is the sum of the two messages, without the advisor.
    advised["message"]["usage"]["iterations"] = [
        usage("message", 1, 5, 100, 1000),
        usage("advisor_message", 50, 0, 0, 600, model="model-b"),
        usage("message", 0, 15, 200, 3000),
    ]
    computer.log("aaaa", advised)

    computer.run("add", "7")

    row = computer.rows["7"]
    assert (row["input"], row["cache_writes"]) == (51, 20)
    assert (row["cache_reads"], row["output"]) == (300, 4600)
    assert row["models"] == ["model-a high", "model-b advisor_message"]


@pytest.mark.parametrize("replied", [False, True], ids=["before a reply", "after a turn"])
def test_the_wait_for_a_message_of_another_session_is_no_work(
    computer: Computer, replied: bool
) -> None:
    ended = reply(0, "m1")
    ended["message"]["stop_reason"] = "end_turn"
    computer.log(
        "aaaa",
        owner(0, "<command-name>/effort</command-name>", origin=None),
        *([ended] if replied else []),
        # Nothing runs for 15 minutes.
        owner(15, "Another session sent this.", origin={"kind": "peer"}, isMeta=True),
        reply(17, "m2"),
    )

    computer.run("add", "7")

    assert computer.rows["7"]["worked_minutes"] == 2


def test_the_wait_of_a_subagent_after_its_report_is_no_work(computer: Computer) -> None:
    computer.log(
        "aaaa",
        owner(0, "Start a subagent."),
        reply(1, "m1", call("t1", "Agent")),
        result(1, "t1", "It runs."),
        reply(1, "m2"),
        owner(3, "The report", origin={"kind": "peer", "handback": True}, isMeta=True),
        reply(4, "m3"),
        # The owner is away for 10 minutes.
        owner(14, "Ask it again."),
        reply(14, "m4", call("t2", "SendMessage")),
        result(14, "t2", "Sent."),
    )
    fields = {"isSidechain": True, "agentId": "1"}
    computer.log(
        "aaaa/subagents/agent-1",
        owner(1, "Review it.", origin=None, **fields),
        reply(3, "s1", call("h", "SubagentHandback")),
        result(3, "h", "Delivered."),
        # The subagent is idle for 11 minutes.
        owner(14, "Look again.", origin={"kind": "coordinator"}, isMeta=True, **fields),
        reply(15, "s2"),
    )

    computer.run("add", "7")

    # 0 to 4, and the subagent from 14 to 15.
    assert computer.rows["7"]["worked_minutes"] == 5


def test_a_check_with_a_full_path_counts(computer: Computer) -> None:
    computer.log(
        "aaaa",
        reply(1, "m1", call("t1", command="uv run C:/a/folder/check.py")),
        result(5, "t1", "[OK] All 11 steps passed."),
    )

    computer.run("add", "7")

    assert (computer.rows["7"]["checks"], computer.rows["7"]["failed_checks"]) == (1, 0)


def test_two_checks_in_one_command_count_as_two(computer: Computer) -> None:
    computer.log(
        "aaaa",
        reply(1, "m1", call("t1", command="uv run check.py; uv run check.py")),
        result(9, "t1", "[OK] All 11 steps passed.\n[OK] All 11 steps passed."),
    )

    computer.run("add", "7")

    assert (computer.rows["7"]["checks"], computer.rows["7"]["failed_checks"]) == (2, 0)


@pytest.mark.parametrize(
    ("command", "outcome", "checks"),
    [
        ("uv run check.py", "completed (exit code 0)", (1, 0)),
        ("uv run check.py", "failed with exit code 1", (1, 1)),
        # The folder was wrong, so nothing ran.
        ("uv run check.py", "failed with exit code 2", (0, 0)),
    ],
)
def test_a_notification_gives_the_result_of_a_check_in_the_background(
    computer: Computer, command: str, outcome: str, checks: tuple[int, int]
) -> None:
    computer.log(
        "aaaa",
        reply(1, "m1", call("t1", command=command, run_in_background=True)),
        result(1, "t1", "Command running in background with ID: b1."),
        notification(5, "t1", outcome),
    )

    computer.run("add", "7")

    assert (computer.rows["7"]["checks"], computer.rows["7"]["failed_checks"]) == checks


def test_a_failed_check_without_its_last_line_counts_as_failed(computer: Computer) -> None:
    computer.log(
        "aaaa",
        reply(1, "m1", call("t1", command="uv run check.py")),
        result(5, "t1", "Exit code 1\nThe output is cut.", error=True),
    )

    computer.run("add", "7")

    assert (computer.rows["7"]["checks"], computer.rows["7"]["failed_checks"]) == (1, 1)


def test_time_in_which_two_agents_work_counts_once(computer: Computer) -> None:
    computer.log("aaaa", owner(0, "go"), reply(10, "m1"))
    computer.log(
        "aaaa/subagents/agent-1",
        owner(5, "Review it.", origin=None, isSidechain=True),
        reply(12, "s1"),
    )

    computer.run("add", "7")

    assert computer.rows["7"]["worked_minutes"] == 12


def test_a_queued_message_in_an_unknown_format_is_named_and_no_row_is_written(
    computer: Computer, capsys: pytest.CaptureFixture[str]
) -> None:
    queued = {"type": "attachment", "timestamp": at(2), "attachment": {"type": "queued_command"}}
    computer.log("aaaa", reply(1, "m1"), queued)

    assert computer.run("add", "7") == 1

    assert "aaaa.jsonl, line 2" in capsys.readouterr().err
    assert computer.rows == {}
