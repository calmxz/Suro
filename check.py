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
    failed = []
    for name, folder, command in STEPS:
        print(f"\n== {name}", flush=True)
        if not run_step(folder, command):
            failed.append(name)

    print()
    if failed:
        print("[ERROR] Failed: " + ", ".join(failed))
        return 1
    print(f"[OK] All {len(STEPS)} steps passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
