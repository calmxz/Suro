# /// script
# requires-python = ">=3.15"
# ///
"""Runs every check and every test: uv run check.py"""

import os
import shutil
import subprocess
import sys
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
    ("Behavior tests", SERVER, "uv run pytest"),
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


def run_step(folder: Path, command: str) -> bool:
    program, *arguments = command.split()
    path = shutil.which(program)
    if path is None:
        print(f"{program} is not installed.")
        return False
    # The environment of this script is not the environment of the server.
    environment = {name: value for name, value in os.environ.items() if name != "VIRTUAL_ENV"}
    result = subprocess.run([path, *arguments], check=False, cwd=folder, env=environment)
    return result.returncode == 0


def main() -> int:
    print("\n== File sizes", flush=True)
    large = large_files()
    if large:
        print("Split each file by its jobs. Do not trim it to fit.")
        print("\n".join(large))
        print("\n[ERROR] Failed: File sizes. The later steps did not run.")
        return 1
    # The quick steps come first, so a failure costs seconds and not the time of the tests.
    for name, folder, command in STEPS:
        print(f"\n== {name}", flush=True)
        if not run_step(folder, command):
            if name in REPAIRS:
                print(f"To repair it, run {REPAIRS[name]}")
            print(f"\n[ERROR] Failed: {name}. The later steps did not run.")
            return 1

    print()
    print(f"[OK] All {len(STEPS) + 1} steps passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
