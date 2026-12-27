# /// script
# requires-python = ">=3.15"
# ///
"""Runs every check and every test: uv run check.py

CI runs three parts on three computers: --part browser-1 and --part browser-2 each run half of the
browser tests, and --part rest runs everything else. --part quick runs only the format, lint, and
type checks, in a few seconds. The local commit hook runs it.
"""

import argparse
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).parent
SERVER = ROOT / "server"
WEB = ROOT / "web"

DATABASE = ("Test database", ROOT, "docker compose up --detach --wait")
BROWSER = ("Browser tests", WEB, "npm run test:browser")
# Git ignores .claude, so CI and a new copy of the repo do not have this test.
HOOK_TEST = ".claude/hooks/command-guard.test.mjs"

QUICK = [
    ("Python format", SERVER, "uv run ruff format --check . ../check.py --config ruff.toml"),
    ("Python lint", SERVER, "uv run ruff check . ../check.py --config ruff.toml"),
    ("Python types", SERVER, "uv run ty check . ../check.py"),
    ("TypeScript format", WEB, "npm run format:check"),
    ("TypeScript lint", WEB, "npm run lint"),
    ("TypeScript types", WEB, "npm run typecheck"),
]
if (ROOT / HOOK_TEST).is_file():
    QUICK.append(("Claude Code hook", ROOT, f"node --test {HOOK_TEST}"))
STEPS = [
    *QUICK,
    ("Generated types are up to date", WEB, "npm run types:check"),
    DATABASE,
]

# The test steps use their own databases and ports, so they run at the same time. A passed
# test step prints only its last line. Its full output is long, and it has the tracebacks
# that the browser tests expect.
TESTS = [
    # pytest.ini sets the workers.
    ("Behavior tests", SERVER, "uv run pytest"),
    BROWSER,
]

# The command that repairs a failed step.
REPAIRS = {
    "Python format": "uv run ruff format . ../check.py --config ruff.toml, in server/",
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
    parser.add_argument("--part", choices=["quick", "browser-1", "browser-2", "rest"])
    part = parser.parse_args().part
    steps, tests = STEPS, TESTS
    if part == "quick":
        steps, tests = QUICK, []
    elif part == "rest":
        tests = [test for test in TESTS if test is not BROWSER]
    elif part is not None:
        half = part.removeprefix("browser-")
        steps = [DATABASE]
        name, folder, command = BROWSER
        tests = [(name, folder, f"{command} -- --shard={half}/2")]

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
    # The quick steps come first, so a failure costs seconds and not the time of the tests.
    times = []
    for name, folder, command in steps:
        print(f"\n== {name}", flush=True)
        passed, output, seconds = run_step(folder, command, quiet=False)
        write(output)
        times.append(f"{seconds:7.1f} s  {name}")
        if not passed:
            if name in REPAIRS:
                print(f"To repair it, run {REPAIRS[name]}")
            return finish(start, times, f"{name}. The later steps did not run")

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
