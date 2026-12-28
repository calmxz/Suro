"""When the screens say that the wait can take a few minutes."""

import asyncio

import pytest

from suro.database import Database
from suro.outside import OcrPage, OutsideServices
from suro.outside.storage import LocalStorage
from tests.material.test_photos import give, photo
from tests.material.test_scans import SCAN, shown
from tests.ocr_support import ScriptedOcr
from tests.quiz_support import REFUSED
from tests.support import (
    PICTURE,
    FixedClock,
    HeldAi,
    ai_reply,
    give_pdf,
    open_client,
)


@pytest.fixture
def ocr() -> ScriptedOcr:
    return ScriptedOcr()


@pytest.mark.parametrize("kind", ["photos", "pdf"])
async def test_six_pages_are_not_long_once_the_ocr_has_read_them(
    empty_database: Database,
    clock: FixedClock,
    storage: LocalStorage,
    ocr: ScriptedOcr,
    kind: str,
) -> None:
    ocr.replies = [OcrPage(SCAN, 0.99)] * 6
    held = HeldAi("split")
    held.replies = [REFUSED, ai_reply()]
    outside = OutsideServices(ai=held, clock=clock, storage=storage, ocr=ocr)
    async with open_client(empty_database, outside) as client, asyncio.timeout(20):
        given = asyncio.create_task(
            give(client, *[photo()] * 6) if kind == "photos" else give_pdf(client, [PICTURE] * 6)
        )
        await held.asked.wait()
        [session] = (await client.get("/api/materials")).json()
        first = await shown(client, session["id"])
        held.release.set()
        await given
        refused = await shown(client, session["id"])
        held.release.clear()
        held.asked.clear()
        again = asyncio.create_task(client.post(f"/api/materials/{session['id']}/split-again"))
        await held.asked.wait()
        second = await shown(client, session["id"])
        held.release.set()
        await again

    assert len(ocr.images) == 6
    assert [first["activity"], refused["state"], second["activity"]] == [
        "writing_objectives",
        "refused",
        "writing_objectives",
    ]
    assert [view["is_long"] for view in (first, refused, second)] == [False, False, False]
