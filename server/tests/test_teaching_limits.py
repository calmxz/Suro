import asyncio
from datetime import UTC, datetime

import httpx
import pytest
from sqlalchemy import select

from suro import teaching
from suro.database import Database
from suro.models import Learner
from suro.outside import OutsideServices
from suro.outside.storage import LocalStorage
from tests.support import (
    FixedClock,
    HeldAi,
    ScriptedAi,
    ai_reply,
    give_pdf,
    open_client,
    spend,
)
from tests.teaching_support import (
    MESSAGES,
    OFFER,
    SPLIT,
    START,
    TEACHING,
    events,
    rated,
    ready_material,
    said,
    send,
    started,
    tutor_requests,
)


@pytest.mark.parametrize("text", ["", "  \n\t "])
async def test_an_empty_message_makes_no_ai_call(
    client: httpx.AsyncClient, ai: ScriptedAi, text: str
) -> None:
    material_id = await started(client, ai)
    asked = len(ai.requests)

    response = await client.post(MESSAGES.format(material_id), json={"text": text})

    assert response.status_code == 400
    assert response.json()["detail"] == teaching.EMPTY_MESSAGE
    assert len(ai.requests) == asked


async def test_a_message_over_the_limit_is_refused_before_any_ai_call(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor_rating"] = rated("weak")
    ai.scripts["tutor_move"] = [said()]
    material_id = await started(client, ai)
    asked = len(ai.requests)
    path = MESSAGES.format(material_id)

    longest = await client.post(path, json={"text": "x" * teaching.MESSAGE_LIMIT})
    too_long = await client.post(path, json={"text": "x" * (teaching.MESSAGE_LIMIT + 1)})
    too_large = await client.post(
        path, content=b"x", headers={"Content-Length": "1000000", "Content-Type": "text/json"}
    )

    assert longest.status_code == 200
    assert (too_long.status_code, too_large.status_code) == (413, 413)
    assert len(ai.requests) == asked + 2


async def test_two_messages_at_once_make_one_reply(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi()
    held.release.set()
    held.replies = [ai_reply(SPLIT)]
    held.scripts["tutor"] = [said()]
    held.scripts["tutor_rating"] = rated("weak")
    held.scripts["tutor_move"] = [said()]
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await started(client, held)
        held.release.clear()
        held.asked.clear()

        async def message() -> httpx.Response:
            return await client.post(MESSAGES.format(material_id), json={"text": "Energy."})

        first, second = asyncio.create_task(message()), asyncio.create_task(message())
        async with asyncio.timeout(5):
            done, _ = await asyncio.wait([first, second], return_when=asyncio.FIRST_COMPLETED)
        refused = done.pop().result()
        held.release.set()
        replies = await asyncio.gather(first, second)

    assert sorted(reply.status_code for reply in replies) == [200, 409]
    assert refused.json()["detail"] == teaching.BUSY
    assert [r.job for r in tutor_requests(held)] == ["tutor", "tutor_rating", "tutor_move"]


async def test_the_screen_says_that_suro_is_writing_while_a_reply_on_its_material_runs(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi()
    held.release.set()
    held.replies = [ai_reply(SPLIT)]
    held.scripts["tutor"] = [said()]
    held.scripts["tutor_rating"] = rated("weak")
    held.scripts["tutor_move"] = [said()]
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        other_id = await ready_material(client, held)
        material_id = await started(client, held)
        before = (await client.get(TEACHING.format(material_id))).json()
        held.release.clear()
        held.asked.clear()
        message = asyncio.create_task(
            client.post(MESSAGES.format(material_id), json={"text": "Energy."})
        )
        async with asyncio.timeout(5):
            await held.asked.wait()
        during = (await client.get(TEACHING.format(material_id))).json()
        other = (await client.get(TEACHING.format(other_id))).json()
        held.release.set()
        await message
        after = (await client.get(TEACHING.format(material_id))).json()

    assert [before["writing"], during["writing"], after["writing"]] == [False, True, False]
    assert other["writing"] is False
    assert (len(during["turns"]), len(after["turns"])) == (1, 3)


async def test_an_answer_to_the_offer_while_a_reply_runs_is_refused(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi()
    held.release.set()
    held.replies = [ai_reply(SPLIT)]
    held.scripts["tutor"] = [said()]
    held.scripts["tutor_rating"] = rated("strong")
    held.scripts["tutor_move"] = [said()]
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await started(client, held)
        await send(client, material_id, "Strong.")
        offered = await send(client, material_id, "Strong.")
        held.release.clear()
        held.asked.clear()
        message = asyncio.create_task(
            client.post(MESSAGES.format(material_id), json={"text": "Strong."})
        )
        async with asyncio.timeout(5):
            await held.asked.wait()
        accepted = await client.post(OFFER.format(material_id), json={"accept": True})
        held.release.set()
        await message
        after = (await client.get(TEACHING.format(material_id))).json()

    assert offered[-1]["state"] == "offer_open"
    assert (accepted.status_code, accepted.json()["detail"]) == (409, teaching.BUSY)
    assert after["state"] == "offer_open"


async def test_a_held_step_with_no_reply_running_is_not_writing(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await started(client, ai)
    # A server that stopped during a reply leaves the step held until it expires.
    async with empty_database.transaction() as db:
        (await db.scalars(select(Learner))).one().step_started_at = clock.now()

    shown = (await client.get(TEACHING.format(material_id))).json()

    assert shown["writing"] is False


async def test_a_used_up_budget_refuses_a_message_with_the_reset_date(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await started(client, ai)
    asked = len(ai.requests)
    clock.time = datetime(2026, 3, 20, tzinfo=UTC)
    await spend(empty_database, "20", datetime(2026, 3, 12, tzinfo=UTC))

    response = await client.post(MESSAGES.format(material_id), json={"text": "Energy."})

    assert response.status_code == 429
    assert "teach again on 11 April 2026" in response.json()["detail"]
    assert len(ai.requests) == asked


async def test_a_second_start_is_refused(client: httpx.AsyncClient, ai: ScriptedAi) -> None:
    material_id = await started(client, ai)

    again = await client.post(START.format(material_id))

    assert (again.status_code, again.json()["detail"]) == (409, teaching.STARTED)
    assert len(tutor_requests(ai)) == 1


async def test_a_start_before_the_material_is_ready_is_refused(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.replies = [RuntimeError("The split failed.")]
    failed_id = await give_pdf(client, 5)

    not_ready = await client.post(START.format(failed_id))

    assert (not_ready.status_code, not_ready.json()["detail"]) == (409, teaching.NOT_READY)
    assert tutor_requests(ai) == []


async def test_two_starts_at_once_make_one_upload_one_check_and_one_tutor_call(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi()
    held.release.set()
    held.replies = [ai_reply(SPLIT)]
    held.scripts["tutor"] = [said()]
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await ready_material(client, held)
        held.release.clear()
        held.asked.clear()

        async def start() -> httpx.Response:
            return await client.post(START.format(material_id))

        first, second = asyncio.create_task(start()), asyncio.create_task(start())
        async with asyncio.timeout(5):
            done, _ = await asyncio.wait([first, second], return_when=asyncio.FIRST_COMPLETED)
        refused = done.pop().result()
        held.release.set()
        replies = await asyncio.gather(first, second)

    assert sorted(reply.status_code for reply in replies) == [200, 409]
    assert refused.json()["detail"] == teaching.BUSY
    # The upload of the material, and one upload of the pages of the objective.
    assert len(held.uploads) == 2
    assert held.jobs().count("doubt_check") == 1
    assert len(tutor_requests(held)) == 1


async def test_a_failed_start_can_start_again_and_reads_the_same_upload(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [ConnectionError("The network is down."), said()]
    material_id = await ready_material(client, ai)

    failed = events(await client.post(START.format(material_id)))
    again = events(await client.post(START.format(material_id)))

    assert failed[-1] == {"type": "failed", "detail": "Suro's reply broke off. Start again."}
    assert again[-1]["type"] == "replied"
    assert len(ai.uploads) == 2


async def test_a_message_before_the_start_is_refused(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await ready_material(client, ai)

    early = await client.post(MESSAGES.format(material_id), json={"text": "Hi."})

    assert (early.status_code, early.json()["detail"]) == (409, teaching.NOT_STARTED)
    assert tutor_requests(ai) == []


async def test_an_unknown_material_has_no_teaching(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await ready_material(client, ai)
    unknown = material_id + 1

    message = await client.post(MESSAGES.format(unknown), json={"text": "Hi."})
    start = await client.post(START.format(unknown))
    view = await client.get(TEACHING.format(unknown))

    assert (message.status_code, start.status_code, view.status_code) == (404, 404, 404)
    assert tutor_requests(ai) == []
