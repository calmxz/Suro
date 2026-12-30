# /// script
# requires-python = ">=3.15"
# ///
"""Runs every check and every test but the random orders: uv run check.py

CI runs eight parts at the same time, each on its own computer: --part server-1-of-2 runs one half
of the behavior tests, --part browser-1-of-3 one third of the browser tests, --part orders a minute
of random orders of clicks and answers, --part server-orders a minute of random orders of requests,
and --part rest everything else. --part quick runs only the format, lint, and type checks, in a few
seconds. The local commit hook runs it.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).parent
SERVER = ROOT / "server"
WEB = ROOT / "web"
OCR = ROOT / "ocr"

DATABASE = ("Test database", ROOT, "docker compose up --detach --wait")
BEHAVIOR = ("Behavior tests", SERVER, "uv run pytest")
# With no trace, because Playwright records one of each test, also of a test that passes. To get
# the trace of a test that failed, run its file alone.
BROWSER = ("Browser tests", WEB, "npm run test:browser -- --trace=off")
# Only CI runs them each time: they need a minute of their own, and the ports of the browser tests.
ORDERS = ("Random orders", WEB, "npm run test:orders")
SERVER_ORDERS = (
    "Random orders of requests",
    SERVER,
    "uv run pytest tests/teaching/random_orders.py -rP --show-capture=stdout",
)
WORKFLOW = ROOT / ".github" / "workflows" / "check.yml"
SHARD = re.compile(r"(server|browser)-(\d+)-of-(\d+)")
# Git ignores .claude, so CI and a new copy of the repo do not have this test.
HOOK_TEST = ".claude/hooks/command-guard.test.mjs"

QUICK = [
    ("Python format", SERVER, "uv run ruff format --check . ../check.py ../ocr --config ruff.toml"),
    ("Python lint", SERVER, "uv run ruff check . ../check.py ../ocr --config ruff.toml"),
    ("Python types", SERVER, "uv run ty check . ../check.py"),
    ("OCR types", OCR, "uv run ty check ."),
    ("TypeScript format", WEB, "npm run format:check"),
    ("TypeScript lint", WEB, "npm run lint"),
    ("TypeScript types", WEB, "npm run typecheck"),
]
if (ROOT / HOOK_TEST).is_file():
    QUICK.append(("Claude Code hook", ROOT, f"node --test {HOOK_TEST}"))
STEPS = [
    *QUICK,
    ("OCR tests", OCR, "uv run pytest -q"),
    ("Generated types are up to date", WEB, "npm run types:check"),
    DATABASE,
]

# The test steps use their own databases and ports, so they run at the same time. A passed
# test step prints only its last line. Its full output is long, and it has the tracebacks
# that the browser tests expect.
# pytest.ini sets the workers of the behavior tests.
TESTS = [BEHAVIOR, BROWSER]

# The command that repairs a failed step.
REPAIRS = {
    "Python format": "uv run ruff format . ../check.py ../ocr --config ruff.toml, in server/",
    "TypeScript format": "npm run format, in web/",
    "Generated types are up to date": "npm run types, in web/, and commit src/api.gen.ts",
}

# The limit of the local commit hook: one file holds one job. A token is 4 bytes.
TOKEN_LIMIT = 5000
# A larger file is near the limit, and the check lists it.
NEAR_LIMIT = TOKEN_LIMIT * 9 // 10
# Files that nobody writes by hand, images, and ADRs: one decision stays in one file.
NO_LIMIT = ("docs/adr/", "docs/images/", ".gen.", "uv.lock", "package-lock.json", "prototypes/")


def files_near_limit() -> list[tuple[int, str]]:
    """The size in tokens and the name of each file near or over the limit, largest first."""
    # A new file counts before it is staged.
    listing = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        check=True,
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    near = []
    for name in listing.stdout.splitlines():
        file = ROOT / name
        if any(part in name for part in NO_LIMIT) or not file.is_file():
            continue
        tokens = (file.stat().st_size + 3) // 4
        if tokens > NEAR_LIMIT:
            near.append((tokens, name))
    return sorted(near, reverse=True)


def missing_parts() -> list[str]:
    """The parts that CI must run and does not. Without this check, their tests run nowhere."""
    workflow = WORKFLOW.read_text(encoding="utf-8")
    parts = set(re.findall(r"[\w-]+-of-\d+", workflow))
    counts = {(m[1], int(m[3])) for part in parts if (m := SHARD.fullmatch(part))}
    kinds = [kind for kind, _ in counts]
    missing = [f"{kind}-1-of-1" for kind in ("server", "browser") if kinds.count(kind) != 1]
    missing += [part for part in ("orders", "server-orders") if f'"{part}"' not in workflow]
    needed = {f"{kind}-{n}-of-{count}" for kind, count in counts for n in range(1, count + 1)}
    return [*missing, *sorted(needed - parts)]


def part_name(text: str) -> str:
    match = SHARD.fullmatch(text)
    named = ("quick", "rest", "orders", "server-orders")
    if text in named or (match and 1 <= int(match[2]) <= int(match[3])):
        return text
    message = f"use {', '.join(named)}, server-1-of-2, or browser-1-of-3"
    raise argparse.ArgumentTypeError(message)


def run_step(folder: Path, command: str, *, quiet: bool) -> tuple[bool, bytes, float]:
    """Returns whether the step passed, its output if it is quiet, and its time in seconds."""
    start = time.monotonic()
    program, *arguments = command.split()
    path = shutil.which(program)
    if path is None:
        return False, f"{program} is not installed.\n".encode(), 0.0
    # The environment of this script is not the environment of the server.
    environment = {name: value for name, value in os.environ.items() if name != "VIRTUAL_ENV"}
    result = subprocess.run(
        [path, *arguments],
        check=False,
        cwd=folder,
        env=environment,
        stdout=subprocess.PIPE if quiet else None,
        stderr=subprocess.STDOUT if quiet else None,
    )
    passed = result.returncode == 0
    output = b""
    if quiet:
        lines = result.stdout.strip().splitlines()
        output = b"\n".join(lines[-1:] if passed else lines) + b"\n"
    return passed, output, time.monotonic() - start


def write(output: bytes) -> None:
    # Bytes, because the console cannot encode every character of the output.
    sys.stdout.buffer.write(output)
    sys.stdout.flush()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--part", type=part_name)
    part = parser.parse_args().part
    steps, tests = STEPS, TESTS
    if part == "quick":
        steps, tests = QUICK, []
    elif part == "rest":
        steps, tests = [step for step in STEPS if step is not DATABASE], []
    elif part == "orders":
        steps, tests = [DATABASE, ORDERS], []
    elif part == "server-orders":
        steps, tests = [DATABASE, SERVER_ORDERS], []
    elif part is not None and (match := SHARD.fullmatch(part)):
        steps = [DATABASE]
        name, folder, command = BEHAVIOR if match[1] == "server" else BROWSER
        tests = [(name, folder, f"{command} --shard={match[2]}/{match[3]}")]

    start = time.monotonic()
    print("\n== File sizes", flush=True)
    near = files_near_limit()
    if near:
        print(f"These files are near or over the limit of {TOKEN_LIMIT} tokens:")
        print("\n".join(f"{tokens} tokens  {name}" for tokens, name in near))
    if any(tokens > TOKEN_LIMIT for tokens, _ in near):
        print("Split each file over the limit by its jobs. Do not trim it to fit.")
        print("\n[ERROR] Failed: File sizes. The later steps did not run.")
        return 1
    if part in (None, "rest") and (missing := missing_parts()):
        print(f"\n[ERROR] Failed: {WORKFLOW.name} does not run {', '.join(missing)}.")
        return 1
    # The quick steps come first, so a failure costs seconds and not the time of the tests.
    times = []
    for place, (name, folder, command) in enumerate(steps, 1):
        print(f"\n== {name}", flush=True)
        passed, output, seconds = run_step(folder, command, quiet=False)
        write(output)
        times.append(f"{seconds:7.1f} s  {name}")
        if not passed:
            if name in REPAIRS:
                print(f"To repair it, run {REPAIRS[name]}")
            later = ". The later steps did not run" if tests or place < len(steps) else ""
            return finish(start, times, f"{name}{later}")

    if not tests:
        return finish(start, times, "")
    print(f"\n== Start: {' and '.join(name for name, _, _ in tests)}", flush=True)
    with ThreadPoolExecutor() as pool:
        results = list(pool.map(lambda test: run_step(*test[1:], quiet=True), tests))
    failed = []
    for (name, _, _), (passed, output, seconds) in zip(tests, results, strict=True):
        print(f"\n== {name}", flush=True)
        write(output)
        times.append(f"{seconds:7.1f} s  {name}")
        if not passed:
            failed.append(name)
    return finish(start, times, " and ".join(failed))


def finish(start: float, times: list[str], failed: str) -> int:
    """Prints the time of each step and the result. `failed` names what failed, or is empty."""
    steps = len(times) + 1  # The check of the file sizes has no time.
    times.append(f"{time.monotonic() - start:7.1f} s  In all")
    print("\n== Time of each step")
    print("\n".join(times))
    if failed:
        print(f"\n[ERROR] Failed: {failed}.")
        return 1
    print(f"\n[OK] All {steps} steps passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
