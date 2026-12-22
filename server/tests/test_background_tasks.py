"""A test ends only after the background tasks of the app: see `open_client`."""

import asyncio

import pytest

from suro.database import Database
from suro.models import DoubtCheck
from suro.outside import OutsideServices
from suro.outside.storage import LocalStorage
from tests import support
from tests.quiz_support import answer, in_quiz, saved_answers
from tests.support import FixedClock, HeldAi, app_tasks, open_client
from tests.teaching_support import START, ready_material, rows, said, saved_turns


def set_later(event: asyncio.Event, seconds: float) -> None:
    """Sets the event only after a close that waits for nothing would have ended."""
    asyncio.get_running_loop().call_later(seconds, event.set)


async def test_a_client_closes_only_after_a_running_judge_call_saved_its_verdict(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi("judge")
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await in_quiz(client, held)
        await answer(client, material_id, "Cells make energy.")
        set_later(held.release, 0.2)

    [saved] = await saved_answers(empty_database)
    assert saved.verdict == "move_on"


async def test_a_client_closes_only_after_a_running_tutor_reply_and_its_check_are_saved(
    empty_database: Database,
    clock: FixedClock,
    storage: LocalStorage,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    held = HeldAi("doubt_check")
    held.scripts["tutor"] = [said()]
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await ready_material(client, held)
        real = held.upload
        uploading, go_on = asyncio.Event(), asyncio.Event()

        async def upload(name: str, data: bytes, media_type: str) -> str:
            uploading.set()
            await go_on.wait()
            return await real(name, data, media_type)

        monkeypatch.setattr(held, "upload", upload)
        start = asyncio.create_task(client.post(START.format(material_id)))
        async with asyncio.timeout(5):
            await uploading.wait()
        # The learner leaves the page, and the reply goes on.
        start.cancel()
        await asyncio.wait([start])
        # The reply starts the check after its upload, so the check starts during the close. It
        # ends after the reply.
        set_later(go_on, 0.2)
        set_later(held.release, 0.7)

    assert len(await saved_turns(empty_database)) == 2
    assert len(await rows(empty_database, DoubtCheck)) == 1


async def test_a_task_that_never_ends_fails_the_close_of_its_own_client_and_is_stopped(
    empty_database: Database,
    clock: FixedClock,
    storage: LocalStorage,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(support, "CLOSE_TIME_LIMIT", 0.2)
    held = HeldAi("judge")
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    with pytest.raises(TimeoutError):
        async with open_client(empty_database, outside) as client:
            material_id = await in_quiz(client, held)
            await answer(client, material_id, "Cells make energy.")

    assert app_tasks() == []
