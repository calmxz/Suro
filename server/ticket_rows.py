"""Records how well the agent works on each ticket, one row for each, to show a trend.

Run it in server/: uv run ticket_rows.py <action> ...
  add TICKET [options]   writes the row of a ticket, or replaces it
    --sessions ID ...    the sessions of the ticket, by the start of their IDs. Without it, add takes
                         each session with a reply on a branch whose name holds the number
    --finding REVIEW=N   the proven findings of a review. Repeat it for each review
    --after-merge N      the faults that were found after the merge
    --corrections N      the times that the owner corrected the agent
  show                   prints all rows, oldest first

A value that nobody gave is empty, and shows as "-". A new add keeps the given values of the row
that it replaces, unless it gives them again.

The rows are in docs/local/ticket-rows.json, which Git ignores. The script only reads the session
logs of Claude Code, in ~/.claude/projects, and Git. Claude Code deletes old logs, after 30 days
by default.

What the values mean:
- A session counts whole, also the part on another branch. The script names these branches.
- Tokens are those of the replies in the logs. Claude Code also makes small calls that it does not
  log as replies, so its own totals are higher, mostly in the cache reads.
- The agent works while the main agent or a subagent does. The waits for the next message of the
  owner and for an answer to a question do not count. A wait for the owner to allow a command does
  count, because the log does not tell it apart from the run of the command.
- An accepted suggestion counts as a message of the owner.
- The lines come from the commits on main whose subject names the ticket as (#N). Before the merge,
  they come from the branch, when it is checked out and its name holds the number.
"""

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Iterator
from datetime import datetime
from itertools import pairwise
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parent.parent
PROJECTS = Path.home() / ".claude" / "projects"
ROWS = Path("docs", "local", "ticket-rows.json")

TOKENS = {
    "input": "input_tokens",
    "cache_writes": "cache_creation_input_tokens",
    "cache_reads": "cache_read_input_tokens",
    "output": "output_tokens",
}
GENERATED = (".gen.", "uv.lock", "package-lock.json")

# The text of heredocs and quotes is data and not a command, as in .claude/hooks/command-guard.mjs.
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?\n\s*\2(?=\n|$)", re.DOTALL)
QUOTED = re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"", re.DOTALL)
FULL_CHECK = re.compile(
    r"(?:^|[;&|(\n])\s*(?:\w+=\S*\s+)*(?:timeout\s+\S+\s+)?uv run (?:\./)?check\.py\b(?! --part)"
)
# With a pipe or another command after the check, the exit code is not the one of the check.
CHECK_IS_LAST = re.compile(r"check\.py\s*$")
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
        for name in TOKENS.values():
            if not isinstance(record["message"]["usage"][name], int):
                raise TypeError(name)
        _ = record["message"]["id"], record["message"]["model"]
        for block in record["message"]["content"]:
            if block["type"] == "tool_use":
                _ = block["id"], block["name"], block["input"].get("command")
    elif kind == "user":
        text_of(record["message"]["content"])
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


def results_of(record: Record) -> list[Record]:
    """The results of tools in a record of the type user."""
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
    # A notification ends the wait for a command or a subagent, and not for the owner.
    kind = (record.get("origin") or {}).get("kind", "human")
    return kind == "human" and not text_of(record["message"]["content"]).startswith(INTERRUPTED)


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
        count += human and not text_of(content).startswith(("/", "<command-"))
    return count


def checks_of(records: list[Record]) -> list[bool | None]:
    """For each full check, whether it passed, or None when the log does not say so."""
    commands: dict[str, str] = {}
    outcomes: dict[str, bool | None] = {}
    for record in records:
        for call in calls_of(record):
            command = QUOTED.sub("DATA", HEREDOC.sub(r"\3", call["input"].get("command") or ""))
            if call["name"] in ("Bash", "PowerShell") and FULL_CHECK.search(command):
                commands[call["id"]] = command
                outcomes[call["id"]] = None
        for result in results_of(record) if record["type"] == "user" else []:
            id = result["tool_use_id"]
            if id not in commands:
                continue
            text = text_of(result["content"])
            in_background = " background " in text[:80]
            code = re.match(r"Exit code (\d+)", text)
            if record.get("toolDenialKind") or (code and code[1] == "2"):
                del commands[id], outcomes[id]  # It did not start.
            elif "[OK] All " in text or "[ERROR] Failed: " in text:
                outcomes[id] = "[ERROR] Failed: " not in text
            elif not in_background and CHECK_IS_LAST.search(commands[id]):
                outcomes[id] = not result.get("is_error")
        for id, code in ended_in_background(record):
            if id in commands and CHECK_IS_LAST.search(commands[id]):
                if code == 2:
                    del commands[id], outcomes[id]
                else:
                    outcomes[id] = code == 0
    return list(outcomes.values())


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


def holds_number(branch: str, ticket: str) -> bool:
    return re.search(rf"(?<!\d){ticket}(?!\d)", branch) is not None


def sessions_of(ticket: str, ids: list[str], folder: Path) -> dict[Path, list[Record]]:
    """The logs of the ticket, each with its records. Raises Problem for an ID with no log."""
    # A session in a worktree has its own folder.
    logs = [*folder.glob("*.jsonl")]
    for worktree in folder.parent.glob(f"{folder.name}--claude-worktrees-*"):
        logs += worktree.glob("*.jsonl")
    if ids:
        for id in ids:
            if sum(log.name.startswith(id) for log in logs) != 1:
                raise Problem(f"The ID {id} does not name one session in {folder}.")
        return {log: records_of(log) for log in logs if log.name.startswith(tuple(ids))}
    return {log: records_of(log) for log in logs if on_branch(log, ticket)}


def on_branch(log: Path, ticket: str) -> bool:
    """Whether a model replied on a branch of the ticket.

    A new session often starts on the branch of the ticket before it, and leaves it before the first
    reply. This reads the text only, so that a strange line in another log does no harm.
    """
    branches = set()
    with log.open(encoding="utf-8") as lines:
        for line in lines:
            if re.search(r'"type": ?"assistant"', line):
                branches.update(re.findall(r'"gitBranch": ?"([^"]*)"', line))
    return any(holds_number(branch, ticket) for branch in branches)


def measured_in_logs(sessions: dict[Path, list[Record]], ticket: str) -> tuple[Record, list[str]]:
    """The values from the logs, and what the owner must know about them."""
    notes = []
    replies: dict[str, Record] = {}
    times: list[tuple[float, float]] = []
    checks: list[bool | None] = []
    messages = 0
    starts = []
    for log, records in sessions.items():
        branches = {r.get("gitBranch") or "main" for r in records if r["type"] == "assistant"}
        branches -= {"main", "HEAD"}
        others = sorted(branch for branch in branches if not holds_number(branch, ticket))
        # When no branch holds the number, --sessions named the session, and this says nothing new.
        if others and len(others) < len(branches):
            notes.append(f"Session {log.stem[:8]} counts whole, also its work on {others}.")
        messages += owner_messages(records)
        subagents = log.with_suffix("").glob("subagents/**/*.jsonl")
        for part in [records, *map(records_of, subagents)]:
            times += work_of(part)
            checks += checks_of(part)
            starts += [time_of(r) for r in part if r["type"] == "assistant"]
            # Claude Code writes one record for each block of a reply, each with the whole usage.
            replies |= {r["message"]["id"]: r for r in part if r["type"] == "assistant"}
    if not replies:
        raise Problem("The logs of the ticket hold no reply of a model. No row is written.")
    if None in checks:
        notes.append("The logs do not hold the result of a full check, so failed_checks is empty.")
    models = {
        f"{r['message']['model']} {r.get('effort') or ''}".strip()
        for r in replies.values()
        if r["message"]["model"] != "<synthetic>"
    }
    tokens = {
        name: sum(r["message"]["usage"][key] for r in replies.values())
        for name, key in TOKENS.items()
    }
    return {
        "started": datetime.fromtimestamp(min(starts)).astimezone().isoformat(timespec="minutes"),
        "sessions": len(sessions),
        "models": sorted(models),
        **tokens,
        "worked_minutes": minutes_in_all(times),
        "owner_messages": messages,
        "checks": len(checks),
        "failed_checks": None if None in checks else checks.count(False),
    }, notes


def lines_of(ticket: str, root: Path) -> tuple[Record, list[str]]:
    """The lines that the ticket added and removed, without generated files and documents."""

    def git(*arguments: str) -> str:
        done = subprocess.run(
            ["git", *arguments], check=True, cwd=root, capture_output=True, encoding="utf-8"
        )
        return done.stdout

    subjects = [line.split(" ", 1) for line in git("log", "main", "--format=%H %s").splitlines()]
    commits = [id for id, subject in subjects if re.search(rf"\(#{ticket}\b", subject)]
    branch = git("branch", "--show-current").strip()
    if commits:
        listing = "".join(git("show", "--numstat", "--format=", commit) for commit in commits)
    elif holds_number(branch, ticket):
        listing = git("diff", "--numstat", "main...HEAD")
    else:
        note = f"No commit on main names (#{ticket}), and its branch is not checked out: no lines."
        return {"added": None, "removed": None}, [note]
    added = removed = 0
    for line in listing.splitlines():
        plus, minus, name = line.split("\t")
        document = name.startswith("docs/") or name.rstrip("}").endswith(".md")
        # Git gives no number of lines for a file that is not text.
        if document or plus == "-" or any(part in name for part in GENERATED):
            continue
        added += int(plus)
        removed += int(minus)
    return {"added": added, "removed": removed}, []


def add(options: argparse.Namespace, rows: dict[str, Record], root: Path, projects: Path) -> None:
    ticket = str(options.ticket)
    old = rows.get(ticket, {})
    folder = projects / re.sub(r"[^A-Za-z0-9]", "-", str(root))
    sessions = sessions_of(ticket, options.sessions, folder)
    if sessions:
        row, notes = measured_in_logs(sessions, ticket)
        lines, more = lines_of(ticket, root)
        row |= lines
        notes += more
    elif old:
        row, notes = dict(old), ["The logs are gone, so the measured values stay as they were."]
    else:
        raise Problem(
            f"No session in {folder} has a branch with the number {ticket}. Give --sessions."
        )
    row["findings"] = {**old.get("findings", {}), **dict(options.finding)}
    for name in ("after_merge", "corrections"):
        given = getattr(options, name)
        row[name] = old.get(name) if given is None else given
    rows[ticket] = row
    print("\n".join([f"Row of ticket {ticket}:", *(f"  {k}: {v}" for k, v in row.items())]))
    print("\n".join(f"Note: {note}" for note in notes))


def table(rows: dict[str, Record]) -> str:
    """The rows as lines of text, oldest first."""
    names = ["started", "models", *TOKENS, "worked_minutes", "owner_messages", "checks"]
    names += ["failed_checks", "added", "removed", "findings", "after_merge", "corrections"]
    lines = [["ticket", *names]]
    for ticket, row in sorted(
        rows.items(), key=lambda item: datetime.fromisoformat(item[1]["started"])
    ):
        lines.append([ticket, *(cell(name, row[name]) for name in names)])
    widths = [max(map(len, column)) for column in zip(*lines, strict=True)]
    return "\n".join(
        "  ".join(text.ljust(width) for text, width in zip(line, widths, strict=True)).rstrip()
        for line in lines
    )


def cell(name: str, value: Any) -> str:
    if value is None or value == {}:
        return "-"
    if name == "started":
        return value[:10]
    if isinstance(value, dict):
        return ", ".join(f"{review} {count}" for review, count in value.items())
    if isinstance(value, list):
        return ", ".join(value)
    return f"{value:,}"


def count(text: str) -> int:
    if not text.isdecimal():
        raise argparse.ArgumentTypeError(f"{text!r} is not a count")
    return int(text)


def finding(text: str) -> tuple[str, int]:
    review, _, number = text.rpartition("=")
    if not review:
        raise argparse.ArgumentTypeError(f"{text!r} is not REVIEW=N")
    return review, count(number)


def main(arguments: list[str], root: Path = ROOT, projects: Path = PROJECTS) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    actions = parser.add_subparsers(dest="action", required=True)
    adding = actions.add_parser("add")
    adding.add_argument("ticket", type=count)
    adding.add_argument("--sessions", nargs="+", default=[], metavar="ID")
    adding.add_argument("--finding", type=finding, action="append", default=[], metavar="REVIEW=N")
    adding.add_argument("--after-merge", type=count, metavar="N")
    adding.add_argument("--corrections", type=count, metavar="N")
    actions.add_parser("show")
    options = parser.parse_args(arguments)

    file = root / ROWS
    rows = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    if options.action == "show":
        print(table(rows) if rows else "There are no rows yet.")
        return 0
    try:
        add(options, rows, root, projects)
    except Problem as problem:
        print(problem, file=sys.stderr)
        return 1
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
