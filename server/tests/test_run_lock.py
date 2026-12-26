import asyncio
import os
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.support import SERVER_FOLDER, prepare_test_database

# The only test of the runs that this file starts. It says that it runs, and then it waits.
WAITING_TEST = """
import pathlib, time

def test_waits():
    folder = pathlib.Path(__file__).parent
    (folder / "started").touch()
    end = time.monotonic() + 60
    while not (folder / "go").exists():
        assert time.monotonic() < end
        time.sleep(0.05)
"""


class Runs:
    """Starts runs of pytest that share a lock."""

    def __init__(self, url: str, folder: Path, arguments: list[str]) -> None:
        self._folder = folder
        self._arguments = arguments
        self._processes: list[subprocess.Popen[str]] = []
        self._environment = {
            name: value for name, value in os.environ.items() if not name.startswith("PYTEST_")
        } | {"SURO_DATABASE_URL": url}

    def start(self, name: str) -> tuple[subprocess.Popen[str], Path]:
        folder = self._folder / name
        folder.mkdir()
        file = folder / "test_waiting.py"
        file.write_text(WAITING_TEST)
        # The file is outside of tests/, so the run needs the conftest by name.
        options = ["-c", "pytest.ini", "-p", "tests.conftest", *self._arguments]
        # Without this, pytest lists every folder above the file. In the folder for temporary
        # files, it then fails when another program deletes something during the list.
        options.append(f"--confcutdir={folder}")
        process = subprocess.Popen(
            [sys.executable, "-m", "pytest", *options, str(file)],
            cwd=SERVER_FOLDER,
            env=self._environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        self._processes.append(process)
        return process, folder

    async def start_and_wait(self, name: str) -> tuple[subprocess.Popen[str], Path]:
        """Returns when the test of the run runs."""
        process, folder = self.start(name)
        end = time.monotonic() + 40
        while not (folder / "started").exists():
            assert process.poll() is None, process.communicate()[0]
            assert time.monotonic() < end
            await asyncio.sleep(0.05)
        return process, folder

    def close(self) -> None:
        for process in self._processes:
            process.kill()
            process.communicate()


@pytest.fixture(scope="module")
async def lock_database() -> str:
    """A lock belongs to one database. With this one, the runs do not meet the run of this test."""
    return await prepare_test_database("suro_run_lock_test")


@pytest.fixture(params=[["-n", "0"], ["-n", "1"]], ids=["one process", "workers"])
def runs(lock_database: str, tmp_path: Path, request: pytest.FixtureRequest) -> Iterator[Runs]:
    runs = Runs(lock_database, tmp_path, request.param)
    yield runs
    runs.close()


async def output_of(process: subprocess.Popen[str]) -> str:
    return (await asyncio.to_thread(process.communicate, timeout=40))[0]


async def test_a_second_run_stops_before_its_first_test_and_names_the_cause(runs: Runs) -> None:
    first, first_folder = await runs.start_and_wait("first")

    second, second_folder = runs.start("second")
    (second_folder / "go").touch()
    second_output = await output_of(second)
    (first_folder / "go").touch()
    first_output = await output_of(first)

    assert "Another run of pytest uses the test databases" in second_output
    assert second.returncode != 0
    assert not (second_folder / "started").exists()
    assert first.returncode == 0, first_output


async def test_a_run_that_was_killed_does_not_stop_the_next_one(runs: Runs) -> None:
    killed, _ = await runs.start_and_wait("killed")
    killed.kill()
    await output_of(killed)

    following, folder = runs.start("following")
    (folder / "go").touch()
    output = await output_of(following)

    assert following.returncode == 0, output
