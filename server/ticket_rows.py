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
that it replaces, and its --sessions, unless it gives them again. When a log of the row is gone, the
values from the logs stay as they were.

The rows are in docs/local/ticket-rows.json, which Git ignores. The script only reads the session
logs of Claude Code, in ~/.claude/projects, and Git. Claude Code deletes old logs, after 30 days
by default.

What the values mean:
- A session counts whole, also the part on another branch. The script names these branches.
- Tokens are those of the replies in the logs, with the advisors that a reply asked. Claude Code also
  makes small calls that it does not log as replies, so its own totals are a little higher.
- The agent works while the main agent, a subagent, or a command in the background does. The waits
  for the next message and for the answer to a question do not count. A wait for the owner to allow
  a command counts as work.
- A suggestion that the owner accepted is no message that the owner typed.
- The lines come from the commits on main whose subject names the ticket as (#N). Before the merge,
  they come from the branch, when it is checked out and its name holds the number.
"""

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from claude_logs import (
    TOKENS,
    Problem,
    Record,
    checks_of,
    minutes_in_all,
    owner_messages,
    records_of,
    time_of,
    usage_of,
    work_of,
)

ROOT = Path(__file__).parent.parent
PROJECTS = Path.home() / ".claude" / "projects"
ROWS = Path("docs", "local", "ticket-rows.json")

GENERATED = (".gen.", "uv.lock", "package-lock.json")


def holds_number(branch: str, ticket: str) -> bool:
    return re.search(rf"(?<!\d){ticket}(?!\d)", branch) is not None


def logs_of(ticket: str, ids: list[str], folder: Path) -> list[Path]:
    """The logs of these sessions, or without IDs, of each session on a branch of the ticket."""
    # A session in a worktree has its own folder.
    folders = [folder, *folder.parent.glob(f"{folder.name}--claude-worktrees-*")]
    logs = [log for each in folders for log in each.glob("*.jsonl")]
    if not ids:
        return [log for log in logs if on_branch(log, ticket)]
    for id in ids:
        if sum(log.name.startswith(id) for log in logs) != 1:
            raise Problem(f"The ID {id} does not name one session in {folder}.")
    return [log for log in logs if log.name.startswith(tuple(ids))]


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


def measured_in_logs(logs: list[Path], ticket: str) -> tuple[Record, list[str]]:
    """The values from the logs, and what the owner must know about them."""
    notes = []
    replies: dict[str, Record] = {}
    times: list[tuple[float, float]] = []
    checks: list[bool | None] = []
    messages = 0
    starts = []
    for log in logs:
        records = records_of(log)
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
    usage = [part for reply in replies.values() for part in usage_of(reply)]
    return {
        "started": datetime.fromtimestamp(min(starts)).astimezone().isoformat(timespec="minutes"),
        "sessions": sorted(log.stem for log in logs),
        # Claude Code writes an error message of its own as a reply of the model "<synthetic>".
        "models": sorted({model for model, _ in usage if model != "<synthetic>"}),
        **{name: sum(tokens[name] for _, tokens in usage) for name in TOKENS},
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
    named = options.sessions or old.get("named_sessions", [])
    gone = [
        id
        for id in old.get("sessions", [])
        if not list(projects.glob(f"{folder.name}*/{id}.jsonl"))
    ]
    if gone and not options.sessions:
        row = dict(old)
        notes = [f"The logs of {len(gone)} sessions are gone, so the values from the logs stay."]
    else:
        logs = logs_of(ticket, named, folder)
        if not logs:
            raise Problem(
                f"No session in {folder} has a branch with the number {ticket}. Give --sessions."
            )
        row, notes = measured_in_logs(logs, ticket)
        row["named_sessions"] = row["sessions"] if named else []
    lines, more = lines_of(ticket, root)
    if more and old.get("added") is not None:
        lines = {name: old[name] for name in lines}
        more = ["Git does not show the lines of the ticket now, so the old ones stay."]
    row |= lines
    notes += more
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
