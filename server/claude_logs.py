"""Reads the session logs of Claude Code, for ticket_rows.py.

Nobody documents the format of these logs. This file holds all that the script knows about it, and
raises Problem for a line that it could count wrong. A reply is one answer of a model.
"""

import json
import re
from collections.abc import Iterator
from datetime import datetime
from itertools import pairwise
from pathlib import Path
from typing import Any

# The kinds of token in a row, and their names in the logs.
TOKENS = {
    "input": "input_tokens",
    "cache_writes": "cache_creation_input_tokens",
    "cache_reads": "cache_read_input_tokens",
    "output": "output_tokens",
}

# The text of heredocs and quotes is data and not a command, as in .claude/hooks/command-guard.mjs.
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?\n\s*\2(?=\n|$)", re.DOTALL)
QUOTED = re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"", re.DOTALL)
FULL_CHECK = re.compile(
    r"(?:^|[;&|(\n])\s*(?:\w+=\S*\s+)*(?:timeout\s+\S+\s+)?uv run (?:\S*[/\\])?check\.py\b(?! --part)"
)
# With a pipe or another command after the check, the exit code is not the one of the check.
CHECK_IS_LAST = re.compile(r"check\.py\s*$")
PASSED, FAILED = "[OK] All ", "[ERROR] Failed: "
RESULT = re.compile(f"{re.escape(PASSED)}|{re.escape(FAILED)}")
INTERRUPTED = "[Request interrupted by user"

type Record = dict[str, Any]


class Problem(Exception):
    """The script cannot measure. The text says why."""


def records_of(file: Path) -> list[Record]:
    """The records of a log. Raises Problem for a line that this script could count wrong."""
    records = []
    lines = file.read_text(encoding="utf-8").split("\n")
    # The last line has no end while Claude Code still writes it.
    for number, line in enumerate(lines[:-1], start=1):
        try:
            record = json.loads(line)
            check_format(record)
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            reason = f"{type(error).__name__}: {error}"
            raise Problem(
                f"{file.name}, line {number} has an unknown format ({reason}). No row is written."
            ) from error
        records.append(record)
    return records


def check_format(record: Record) -> None:
    kind = record["type"]
    message = record.get("message")
    if kind == "assistant":
        for _, tokens in usage_of(record):
            if not all(isinstance(number, int) for number in tokens.values()):
                raise TypeError("a number of tokens")
        # A missing field raises here, where the message names the line.
        _ = record["message"]["id"]
        for block in record["message"]["content"]:
            if block["type"] == "tool_use":
                _ = block["id"], block["name"], block["input"].get("command")
    elif kind == "user":
        text_of(record["message"]["content"])
        for result in results_of(record):
            _ = result["tool_use_id"], text_of(result.get("content") or "")
        if not (
            results_of(record)
            or record.get("origin")
            or record.get("isSidechain")
            or record.get("agentId")
            or by_harness(record)
        ):
            raise ValueError("a message with no sender")
    elif isinstance(message, dict) and "usage" in message:
        raise ValueError(f"a reply of the type {kind!r}")
    if kind in ("assistant", "user"):
        time_of(record)


def by_harness(record: Record) -> bool:
    """Whether Claude Code or a script wrote this message, which has no origin."""
    return bool(
        record.get("isMeta")
        or record.get("isCompactSummary")
        or record.get("promptSource") == "sdk"
        or text_of(record["message"]["content"]).startswith(("<", INTERRUPTED))
    )


def text_of(content: str | list[Record]) -> str:
    if isinstance(content, str):
        return content
    return "\n".join(block.get("text", "") for block in content)


def usage_of(reply: Record) -> list[tuple[str, dict[str, int]]]:
    """The model and the tokens of a reply, and those of each advisor that it asked."""
    message = reply["message"]
    # The top level of the usage is the sum of the parts of the type "message", and no others.
    others = [p for p in message["usage"].get("iterations") or [] if p["type"] != "message"]
    parts = [(message["model"], reply.get("effort"), message["usage"])]
    parts += [(part.get("model") or message["model"], part["type"], part) for part in others]
    return [
        (f"{model} {detail or ''}".strip(), {name: part[key] for name, key in TOKENS.items()})
        for model, detail, part in parts
    ]


def results_of(record: Record) -> list[Record]:
    """The results of tools in a record."""
    if record["type"] != "user":
        return []
    content = record["message"]["content"]
    if isinstance(content, str):
        return []
    return [block for block in content if block["type"] == "tool_result"]


def time_of(record: Record) -> float:
    return datetime.fromisoformat(record["timestamp"]).timestamp()


def calls_of(record: Record) -> list[Record]:
    if record["type"] != "assistant":
        return []
    return [block for block in record["message"]["content"] if block["type"] == "tool_use"]


def work_of(records: list[Record]) -> Iterator[tuple[float, float]]:
    """The times in which one agent worked, each with its start and its end."""
    talk = sorted((r for r in records if r["type"] in ("assistant", "user")), key=time_of)
    questions = {
        call["id"] for r in talk for call in calls_of(r) if call["name"] == "AskUserQuestion"
    }
    for before, after in pairwise(talk):
        if not ends_a_wait(after, questions):
            yield time_of(before), time_of(after)


def ends_a_wait(record: Record, questions: set[str]) -> bool:
    if record["type"] == "assistant":
        return False
    results = results_of(record)
    if results:
        return any(result["tool_use_id"] in questions for result in results)
    # A notification can end the run of a command in the background, which is work. Before each
    # other message this agent was idle. When its subagents worked, their own logs hold the time.
    kind = (record.get("origin") or {}).get("kind")
    interrupted = text_of(record["message"]["content"]).startswith(INTERRUPTED)
    return kind != "task-notification" and not interrupted


def minutes_in_all(times: list[tuple[float, float]]) -> int:
    """The length of the times together. Time in which two agents worked counts once."""
    seconds = end = 0.0
    for start, stop in sorted(times):
        seconds += max(0.0, stop - max(start, end))
        end = max(end, stop)
    return round(seconds / 60)


def owner_messages(records: list[Record]) -> int:
    count = 0
    for record in records:
        if record["type"] == "user":
            sender, content = record, record["message"]["content"]
        # A message that the owner typed while the agent worked.
        elif (sender := record.get("attachment") or {}).get("type") == "queued_command":
            content = sender["prompt"]
        else:
            continue
        human = (sender.get("origin") or {}).get("kind") == "human"
        typed = human and sender.get("promptSource") != "suggestion_accepted"
        count += typed and not text_of(content).startswith(("/", "<command-"))
    return count


def checks_of(records: list[Record]) -> list[bool | None]:
    """For each full check, whether it passed, or None when the log does not say so."""
    commands: dict[str, str] = {}
    # One command can run more than one check.
    outcomes: dict[str, list[bool | None]] = {}

    def exited(id: str, code: int) -> None:
        if code == 2:
            del commands[id], outcomes[id]  # The check did not start.
        elif len(outcomes[id]) == 1 and CHECK_IS_LAST.search(commands[id]):
            outcomes[id] = [code == 0]

    for record in records:
        for call in calls_of(record):
            command = QUOTED.sub("DATA", HEREDOC.sub(r"\3", call["input"].get("command") or ""))
            runs = len(FULL_CHECK.findall(command))
            if call["name"] in ("Bash", "PowerShell") and runs:
                commands[call["id"]] = command
                outcomes[call["id"]] = [None] * runs
        for result in results_of(record):
            id = result["tool_use_id"]
            if id not in commands:
                continue
            text = text_of(result.get("content") or "")
            code = re.match(r"Exit code (\d+)", text)
            printed = [mark == FAILED for mark in RESULT.findall(text)]
            if record.get("toolDenialKind"):
                del commands[id], outcomes[id]
            elif len(outcomes[id]) == 1 and printed:
                outcomes[id] = [not any(printed)]
            elif len(outcomes[id]) == len(printed):
                outcomes[id] = [not failed for failed in printed]
            elif " background " not in text[:80]:
                exited(id, int(code[1]) if code else int(bool(result.get("is_error"))))
        for id, code in ended_in_background(record):
            if id in commands:
                exited(id, code)
    return [outcome for each in outcomes.values() for outcome in each]


def ended_in_background(record: Record) -> Iterator[tuple[str, int]]:
    """The ID and the exit code of each command that a notification in this record names."""
    if record["type"] == "assistant":
        return
    # Claude Code puts a notification in one of several types of record.
    text = json.dumps(record)
    for notification in re.findall(r"<task-notification>.*?</task-notification>", text):
        id = re.search(r"<tool-use-id>(\w+)</tool-use-id>", notification)
        code = re.search(r"exit code (\d+)\)?</summary>", notification)
        if id and code:
            yield id[1], int(code[1])
