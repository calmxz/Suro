"""Copies and changes the main database of this computer: uv run migrate.py copy, or apply suro.

`uv run migrate.py apply online` changes the database of SURO_ONLINE_DATABASE_URL.

Plain `alembic` commands reach only the copy: see ADR 0023.
"""

import argparse
import asyncio
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import URL, make_url
from sqlalchemy.ext.asyncio import create_async_engine

from suro.outside import SystemClock
from suro.settings import COPY_DATABASE, LOCAL_DATABASE_URL

SERVER = Path(__file__).parent
BACKUPS = SERVER.parent / "docs" / "local" / "backups"
# The dumps of old copies that stay. Nothing deletes a dump of the main database.
KEPT_COPIES = 10
MAIN = make_url(LOCAL_DATABASE_URL).database or ""
# The name of the database online, in the command and in the name of its dumps.
ONLINE = "online"
IN_CONTAINER = ["docker", "compose", "exec", "-T", "database"]


def make_empty(name: str) -> None:
    """Deletes the database, if it exists, and makes it again with nothing in it."""
    if name == MAIN:
        raise ValueError(f"{name} is the main database, and nothing here deletes it")
    # Each statement needs its own option, because neither can run in a transaction.
    sql = [f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)', f'CREATE DATABASE "{name}"']
    subprocess.run(
        [*IN_CONTAINER, "psql", "-q", "-U", "suro", "-d", "postgres", "-c", sql[0], "-c", sql[1]],
        check=True,
        cwd=SERVER,
    )


def exists(name: str) -> bool:
    sql = f"SELECT 1 FROM pg_database WHERE datname = '{name}'"
    found = subprocess.run(
        [*IN_CONTAINER, "psql", "-U", "suro", "-d", "postgres", "-tAc", sql],
        check=True,
        cwd=SERVER,
        stdout=subprocess.PIPE,
    )
    return found.stdout.strip() == b"1"


def copy_main(main: str = MAIN, copy: str = COPY_DATABASE, folder: Path = BACKUPS) -> Path | None:
    """Makes the copy again, with every row of the main database.

    It gives the dump of the old copy, which can hold the only rows of a paid run.
    """
    if copy == main:
        raise ValueError(f"{copy} cannot be its own copy, because the copy is deleted first")
    if copy == MAIN:
        # Before the dump: the main database never loses an old dump.
        raise ValueError(f"{copy} is the main database, and never a copy")
    file = dump(copy, folder) if exists(copy) else None
    # The time in the name sorts the dumps. The hyphen keeps out a database with a longer name.
    for old in sorted(folder.glob(f"{copy}-*.dump"))[:-KEPT_COPIES]:
        old.unlink()
    make_empty(copy)
    pipe = f"pg_dump -U suro -Fc '{main}' | pg_restore -U suro -d '{copy}' --exit-on-error"
    subprocess.run([*IN_CONTAINER, "bash", "-o", "pipefail", "-c", pipe], check=True, cwd=SERVER)
    return file


def dump(name: str, folder: Path) -> Path:
    """Writes the whole database to one file. A dump that fails leaves no file."""
    return write_dump(name, folder, [*IN_CONTAINER, "pg_dump", "-U", "suro", "-Fc", name])


def dump_online(url: URL, folder: Path) -> Path:
    """Writes Suro's tables of the database online to one file on this computer.

    Supabase keeps its own tables in other schemas, and its user cannot read all of them.
    """
    query = {name: value for name, value in url.query.items() if name != "ssl"}
    if "ssl" in url.query:
        query["sslmode"] = url.query["ssl"]
    # Without the password: a list of the processes shows the address, and not the environment.
    address = URL.create("postgresql", url.username, None, url.host, url.port, url.database, query)
    environment = os.environ | {
        "ONLINE": address.render_as_string(),
        "PGPASSWORD": str(url.password or ""),
    }
    in_container = [*IN_CONTAINER[:-1], "-e", "ONLINE", "-e", "PGPASSWORD", IN_CONTAINER[-1]]
    dumping = [*in_container, "sh", "-c", 'pg_dump --schema=public -Fc "$ONLINE"']
    return write_dump(ONLINE, folder, dumping, environment)


def write_dump(
    name: str, folder: Path, dumping: list[str], environment: dict[str, str] | None = None
) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / f"{name}-{SystemClock().now().astimezone():%Y%m%d-%H%M%S}.dump"
    part = file.with_suffix(".part")
    try:
        with part.open("wb") as target:
            subprocess.run(dumping, check=True, cwd=SERVER, stdout=target, env=environment)
        part.replace(file)
    finally:
        part.unlink(missing_ok=True)
    return file


async def revision_of(url: str) -> str | None:
    engine = create_async_engine(url)
    try:
        async with engine.connect() as connection:
            return await connection.run_sync(
                lambda sync: MigrationContext.configure(sync).get_current_revision()
            )
    finally:
        await engine.dispose()


def apply(name: str, folder: Path = BACKUPS) -> Path | None:
    """Brings the database to the newest migration. It gives the dump from before the change."""
    url = make_url(LOCAL_DATABASE_URL).set(database=name)
    return dump_and_upgrade(url, lambda: dump(name, folder))


def apply_online(url: URL, folder: Path = BACKUPS) -> Path | None:
    """Brings the database online to the newest migration, as `apply` does."""
    return dump_and_upgrade(url, lambda: dump_online(url, folder))


def dump_and_upgrade(address: URL, make_dump: Callable[[], Path]) -> Path | None:
    url = address.render_as_string(hide_password=False)
    config = Config(SERVER / "alembic.ini")
    config.attributes["database_url"] = url
    if asyncio.run(revision_of(url)) == ScriptDirectory.from_config(config).get_current_head():
        return None
    file = make_dump()
    command.upgrade(config, "head")
    return file


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("copy", help=f"make {COPY_DATABASE} again from {MAIN}")
    applying = actions.add_parser("apply", help="dump a main database, then change it")
    applying.add_argument("database", choices=[MAIN, ONLINE], help="the name, to confirm it")
    arguments = parser.parse_args()
    if arguments.action == "copy":
        old_copy = copy_main()
        print(f"[OK] {COPY_DATABASE} is a new copy of {MAIN}. The dump of the old copy: {old_copy}")
        return 0
    if arguments.database == ONLINE:
        address = os.environ.get("SURO_ONLINE_DATABASE_URL")
        if not address:
            print("[ERROR] SURO_ONLINE_DATABASE_URL is not set.")
            return 1
        file = apply_online(make_url(address))
    else:
        file = apply(arguments.database)
    if file is None:
        print(f"[OK] {arguments.database} already has the newest migration.")
    else:
        print(f"[OK] {arguments.database} has the newest migration. The dump from before: {file}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
