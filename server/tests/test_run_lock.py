import asyncio
import os
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.support import SERVER_FOLDER, prepare_test_database, slot_suffix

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
    """Starts runs of pytest that take their locks in one database."""

    def __init__(self, url: str, folder: Path, arguments: list[str]) -> None:
        self._folder = folder
        self._arguments = arguments
        self._processes: list[subprocess.Popen[str]] = []
        self._environment = {
            name: value for name, value in os.environ.items() if not name.startswith("PYTEST_")
        } | {"SURO_DATABASE_URL": url}

    def start(self, name: str, slot: str = "") -> tuple[subprocess.Popen[str], Path]:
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
            env=self._environment | {"SURO_TEST_SLOT": slot},
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        self._processes.append(process)
        return process, folder

    async def start_and_wait(self, name: str, slot: str = "") -> tuple[subprocess.Popen[str], Path]:
        """Returns when the test of the run runs."""
        process, folder = self.start(name, slot)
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


@pytest.mark.parametrize("slot", ["", "1"], ids=["no slot", "same slot"])
async def test_a_second_run_stops_before_its_first_test_and_names_the_cause(
    runs: Runs, slot: str
) -> None:
    first, first_folder = await runs.start_and_wait("first", slot)

    second, second_folder = runs.start("second", slot)
    (second_folder / "go").touch()
    second_output = await output_of(second)
    (first_folder / "go").touch()
    first_output = await output_of(first)

    assert "Another run of pytest uses the test databases" in second_output
    assert second.returncode != 0
    assert not (second_folder / "started").exists()
    assert first.returncode == 0, first_output


@pytest.mark.parametrize("first_slot", ["", "1"], ids=["none and 2", "1 and 2"])
async def test_two_runs_with_different_slots_work_at_the_same_time(
    runs: Runs, first_slot: str
) -> None:
    first, first_folder = await runs.start_and_wait("first", first_slot)
    second, second_folder = await runs.start_and_wait("second", "2")

    for folder in (first_folder, second_folder):
        (folder / "go").touch()
    outputs = [await output_of(run) for run in (first, second)]

    assert [run.returncode for run in (first, second)] == [0, 0], outputs


async def test_each_slot_has_its_own_databases(monkeypatch: pytest.MonkeyPatch) -> None:
    # This run can have a slot too, and another run can do this test at the same time.
    name = f"suro_slots{slot_suffix()}_run_test"
    urls = []
    for slot in ("", "1", "2"):
        monkeypatch.setenv("SURO_TEST_SLOT", slot)
        urls.append(await prepare_test_database(name))
    assert len(set(urls)) == 3


@pytest.mark.parametrize("slot", ["0", "12", "a", "1\n", "\u0661"])
def test_a_slot_that_is_not_a_digit_from_1_to_9_is_refused(
    monkeypatch: pytest.MonkeyPatch, slot: str
) -> None:
    monkeypatch.setenv("SURO_TEST_SLOT", slot)
    with pytest.raises(ValueError, match="SURO_TEST_SLOT"):
        slot_suffix()


async def test_a_run_that_was_killed_does_not_stop_the_next_one(runs: Runs) -> None:
    killed, _ = await runs.start_and_wait("killed")
    killed.kill()
    await output_of(killed)

    following, folder = runs.start("following")
    (folder / "go").touch()
    output = await output_of(following)

    assert following.returncode == 0, output
