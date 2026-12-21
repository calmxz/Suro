# /// script
# requires-python = ">=3.15"
# ///
"""Runs every check and every test: uv run check.py"""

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

STEPS = [
    ("Python format", SERVER, "uv run ruff format --check . ../check.py --config ruff.toml"),
    ("Python lint", SERVER, "uv run ruff check . ../check.py --config ruff.toml"),
    ("Python types", SERVER, "uv run ty check . ../check.py"),
    ("TypeScript format", WEB, "npm run format:check"),
    ("TypeScript lint", WEB, "npm run lint"),
    ("TypeScript types", WEB, "npm run typecheck"),
    ("Generated types are up to date", WEB, "npm run types:check"),
    ("Test database", ROOT, "docker compose up --detach --wait"),
]

# The test steps use their own databases and ports, so they run at the same time. A passed
# test step prints only its last line. Its full output is long, and it has the tracebacks
# that the browser tests expect.
TESTS = [
    # Each worker has its own database: see prepare_test_database. Each holds up to 5 of the 100
    # connections of Postgres, so the cap keeps room. More workers gave no gain.
    ("Behavior tests", SERVER, "uv run pytest -n auto --maxprocesses=16"),
    ("Browser tests", WEB, "npm run test:browser"),
]

# The command that repairs a failed step.
REPAIRS = {
    "Python format": "uv run ruff format . ../check.py --config ruff.toml, in server/",
    "TypeScript format": "npm run format, in web/",
}

# The limit of the local commit hook: one file holds one job. A token is 4 bytes.
TOKEN_LIMIT = 5000
# Files that nobody writes by hand, and ADRs: one decision stays in one file.
NO_LIMIT = ("docs/adr/", ".gen.", "uv.lock", "package-lock.json", "prototypes/")


def large_files() -> list[str]:
    # A new file counts before it is staged.
    listing = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        check=True,
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    large = []
    for name in listing.stdout.splitlines():
        file = ROOT / name
        if any(part in name for part in NO_LIMIT) or not file.is_file():
            continue
        tokens = (file.stat().st_size + 3) // 4
        if tokens > TOKEN_LIMIT:
            large.append(f"{name}: {tokens} tokens (limit {TOKEN_LIMIT})")
    return large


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


def run_tests() -> list[tuple[str, bool, bytes, float]]:
    """Runs the test steps at the same time, and returns the name and the result of each."""
    with ThreadPoolExecutor() as pool:
        running = [
            (name, pool.submit(run_step, folder, command, quiet=True))
            for name, folder, command in TESTS
        ]
        return [(name, *future.result()) for name, future in running]


def write(output: bytes) -> None:
    # Bytes, because the console cannot encode every character of the output.
    sys.stdout.buffer.write(output)
    sys.stdout.flush()


def main() -> int:
    start = time.monotonic()
    print("\n== File sizes", flush=True)
    large = large_files()
    if large:
        print("Split each file by its jobs. Do not trim it to fit.")
        print("\n".join(large))
        print("\n[ERROR] Failed: File sizes. The later steps did not run.")
        return 1
    # The quick steps come first, so a failure costs seconds and not the time of the tests.
    failed = None
    times = []
    for name, folder, command in STEPS:
        print(f"\n== {name}", flush=True)
        passed, output, seconds = run_step(folder, command, quiet=False)
        write(output)
        times.append(f"{seconds:7.1f} s  {name}")
        if not passed:
            if name in REPAIRS:
                print(f"To repair it, run {REPAIRS[name]}")
            failed = f"{name}. The later steps did not run"
            break
    else:
        print(f"\n== {' and '.join(name for name, _, _ in TESTS)}, at the same time", flush=True)
        failed_tests = []
        for name, passed, output, seconds in run_tests():
            print(f"\n== {name}", flush=True)
            write(output)
            times.append(f"{seconds:7.1f} s  {name}")
            if not passed:
                failed_tests.append(name)
        failed = " and ".join(failed_tests) or None

    times.append(f"{time.monotonic() - start:7.1f} s  In all")
    print("\n== Time of each step")
    print("\n".join(times))
    if failed:
        print(f"\n[ERROR] Failed: {failed}.")
        return 1
    print(f"\n[OK] All {len(STEPS) + len(TESTS) + 1} steps passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
