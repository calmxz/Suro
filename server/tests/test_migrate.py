"""The command that copies and changes the main database, on databases of the tests."""

import asyncio
import os
import subprocess
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import URL, make_url, text
from sqlalchemy.ext import asyncio as sqlalchemy_asyncio

import migrate
from tests.support import SERVER_FOLDER, alembic_config, prepare_test_database, slot_suffix


async def one_migration_behind(name: str) -> str:
    url = await prepare_test_database(name)
    await asyncio.to_thread(command.downgrade, alembic_config(url), "-1")
    return url


def test_the_command_line_of_alembic_reaches_only_the_copy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reached: list[URL] = []

    def stop(url: str | URL, **_: object) -> None:
        reached.append(make_url(url))
        raise ConnectionError

    # A name that does not exist, so that a broken rule cannot change a real database.
    other = "postgresql+asyncpg://suro:suro@127.0.0.1:54329/suro_other_test"
    monkeypatch.setenv("SURO_DATABASE_URL", other)
    monkeypatch.setattr(sqlalchemy_asyncio, "create_async_engine", stop)
    with pytest.raises(ConnectionError):
        command.upgrade(Config(SERVER_FOLDER / "alembic.ini"), "head")
    assert [url.database for url in reached] == ["suro_dev"]


async def test_apply_dumps_the_database_before_it_changes_it(tmp_path: Path) -> None:
    url = await one_migration_behind("suro_apply_test")
    name = make_url(url).database or ""
    before = await migrate.revision_of(url)

    file = await asyncio.to_thread(migrate.apply, name, tmp_path)

    assert file is not None
    after = await migrate.revision_of(url)
    # The dump goes into an empty database, which then has the revision from before the change.
    restored = await prepare_test_database("suro_restored_test")
    empty = make_url(restored).database or ""
    await asyncio.to_thread(migrate.make_empty, empty)
    with file.open("rb") as source:
        await asyncio.to_thread(
            subprocess.run,
            [*migrate.IN_CONTAINER, "pg_restore", "-U", "suro", "-d", empty],
            check=True,
            cwd=SERVER_FOLDER,
            stdin=source,
        )
    assert await migrate.revision_of(restored) == before != after
    assert await asyncio.to_thread(migrate.apply, name, tmp_path) is None
    assert os.listdir(tmp_path) == [file.name]


def in_container(url: URL) -> URL:
    """The dump runs in the container, where the database of the tests has another port."""
    return url.set(port=5432)


async def test_the_dump_of_the_database_online_holds_only_the_tables_of_suro(
    tmp_path: Path,
) -> None:
    url = make_url(await one_migration_behind("suro_online_test"))
    engine = sqlalchemy_asyncio.create_async_engine(url)
    async with engine.begin() as connection:
        await connection.execute(text("DROP SCHEMA IF EXISTS auth CASCADE"))
        await connection.execute(text("CREATE SCHEMA auth"))
        await connection.execute(text("CREATE TABLE auth.of_supabase ()"))
    await engine.dispose()

    file = await asyncio.to_thread(migrate.dump_online, in_container(url), tmp_path)

    listing = await asyncio.to_thread(
        subprocess.run,
        [*migrate.IN_CONTAINER, "pg_restore", "--file=-"],
        check=True,
        cwd=SERVER_FOLDER,
        input=file.read_bytes(),
        capture_output=True,
    )
    sql = str(listing.stdout)
    assert "CREATE TABLE public.learners" in sql
    assert "of_supabase" not in sql
    assert file.name.startswith("online-")


async def test_apply_online_dumps_the_database_before_it_changes_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    url = await one_migration_behind("suro_online_test")
    before = await migrate.revision_of(url)
    dump_online = migrate.dump_online
    at_dump: list[str | None] = []

    def dump(address: URL, folder: Path) -> Path:
        at_dump.append(asyncio.run(migrate.revision_of(url)))
        return dump_online(in_container(address), folder)

    monkeypatch.setattr(migrate, "dump_online", dump)
    file = await asyncio.to_thread(migrate.apply_online, make_url(url), tmp_path)

    assert file is not None
    assert file.stat().st_size > 0
    assert at_dump == [before]
    assert await migrate.revision_of(url) != before


def test_the_dump_online_keeps_ssl_and_shows_no_password_to_a_list_of_processes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ran: list[tuple[list[str], dict[str, str]]] = []

    def record(command: list[str], *, env: dict[str, str], **_: object) -> None:
        ran.append((command, env))

    monkeypatch.setattr(subprocess, "run", record)
    url = make_url("postgresql+asyncpg://me:secret%40@db.example:5432/postgres?ssl=require")
    migrate.dump_online(url, tmp_path)

    [(command, environment)] = ran
    assert "secret" not in " ".join(command)
    assert environment["PGPASSWORD"] == "secret@"
    assert "secret" not in environment["ONLINE"]
    assert environment["ONLINE"].endswith("?sslmode=require")


async def test_apply_online_changes_nothing_when_its_dump_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    url = await one_migration_behind("suro_online_test")
    before = await migrate.revision_of(url)
    monkeypatch.setattr(migrate, "IN_CONTAINER", ["docker", "compose", "exec", "-T", "nothing"])

    with pytest.raises(subprocess.CalledProcessError):
        await asyncio.to_thread(migrate.apply_online, make_url(url), tmp_path)

    assert await migrate.revision_of(url) == before
    assert os.listdir(tmp_path) == []


async def test_a_dump_that_fails_leaves_the_database_and_no_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    url = await one_migration_behind("suro_apply_test")
    before = await migrate.revision_of(url)
    monkeypatch.setattr(migrate, "IN_CONTAINER", [*migrate.IN_CONTAINER, "false"])

    with pytest.raises(subprocess.CalledProcessError):
        await asyncio.to_thread(migrate.apply, make_url(url).database or "", tmp_path)

    assert await migrate.revision_of(url) == before
    assert os.listdir(tmp_path) == []


async def test_the_copy_has_the_rows_of_the_main_database(tmp_path: Path) -> None:
    main = await prepare_test_database("suro_main_test")
    copy = await prepare_test_database("suro_copied_test")
    names = [make_url(url).database or "" for url in (main, copy)]
    engine = sqlalchemy_asyncio.create_async_engine(main)
    async with engine.begin() as connection:
        await connection.execute(text("INSERT INTO learners (spends_owner_budget) VALUES (false)"))
    await engine.dispose()

    await asyncio.to_thread(migrate.copy_main, *names, tmp_path)

    engine = sqlalchemy_asyncio.create_async_engine(copy)
    async with engine.connect() as connection:
        rows = await connection.scalar(text("SELECT count(*) FROM learners"))
    await engine.dispose()
    assert rows == 2


async def test_a_new_copy_keeps_the_newest_dumps_of_the_old_copies(tmp_path: Path) -> None:
    main = await prepare_test_database("suro_main_test")
    copy = await prepare_test_database("suro_copied_test")
    names = [make_url(url).database or "" for url in (main, copy)]
    old = [f"{names[1]}-20260101-0000{n:02}.dump" for n in range(migrate.KEPT_COPIES)]
    of_main = f"{names[0]}-20250101-000000.dump"
    for name in [*old, of_main]:
        (tmp_path / name).touch()

    file = await asyncio.to_thread(migrate.copy_main, *names, tmp_path)

    assert file is not None
    assert file.stat().st_size > 0
    assert sorted(os.listdir(tmp_path)) == sorted([*old[1:], file.name, of_main])


async def test_a_dump_that_fails_leaves_the_old_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    main = await prepare_test_database("suro_main_test")
    copy = await prepare_test_database("suro_copied_test")
    names = [make_url(url).database or "" for url in (main, copy)]
    emptied: list[str] = []

    def fail(name: str, folder: Path) -> Path:
        raise subprocess.CalledProcessError(1, name, str(folder))

    monkeypatch.setattr(migrate, "dump", fail)
    monkeypatch.setattr(migrate, "make_empty", emptied.append)
    with pytest.raises(subprocess.CalledProcessError):
        await asyncio.to_thread(migrate.copy_main, *names, tmp_path)
    assert emptied == []


async def test_the_first_copy_needs_no_dump(tmp_path: Path) -> None:
    main = await prepare_test_database("suro_main_test")
    name = make_url(main).database or ""
    copy = f"suro_first_copy{slot_suffix()}_test"
    drop = f'DROP DATABASE IF EXISTS "{copy}" WITH (FORCE)'
    psql = [*migrate.IN_CONTAINER, "psql", "-q", "-U", "suro", "-d", "postgres", "-c", drop]
    await asyncio.to_thread(subprocess.run, psql, check=True, cwd=SERVER_FOLDER)

    assert await asyncio.to_thread(migrate.copy_main, name, copy, tmp_path) is None
    assert os.listdir(tmp_path) == []


@pytest.mark.parametrize("main", ["suro", "suro_dev"])
def test_no_copy_deletes_the_main_database_or_its_dumps(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, main: str
) -> None:
    dumps = [f"suro-20260101-0000{n:02}.dump" for n in range(migrate.KEPT_COPIES + 1)]
    for name in dumps:
        (tmp_path / name).touch()
    ran: list[object] = []
    # If the guard breaks, this test must not reach the real database.
    monkeypatch.setattr(subprocess, "run", lambda *args, **_: ran.append(args))
    with pytest.raises(ValueError, match="suro"):
        migrate.copy_main(main, "suro", tmp_path)
    assert ran == []
    assert sorted(os.listdir(tmp_path)) == dumps


def test_a_database_is_never_its_own_copy(monkeypatch: pytest.MonkeyPatch) -> None:
    ran: list[object] = []
    monkeypatch.setattr(subprocess, "run", lambda *args, **_: ran.append(args))
    with pytest.raises(ValueError, match="its own copy"):
        migrate.copy_main("suro_same_test", "suro_same_test")
    assert ran == []
