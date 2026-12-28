"""Each instruction on a material with scans says not to guess. The others stay as they were tested."""

import json
import re
from collections.abc import AsyncIterator

import httpx
import pytest

from suro.database import Database
from suro.outside import OcrPage, OutsideServices
from suro.outside.storage import LocalStorage
from tests import review_support
from tests.assessment_support import quizzed_all, start
from tests.material.test_scans import SCAN, ScriptedOcr
from tests.review_support import ask_change, declined
from tests.support import PICTURE, FixedClock, ScriptedAi, checks_ended, give_pdf, open_client
from tests.teaching_support import said

# The reading check has words of its own for the same rule.
RULE = re.compile("Never guess at a word (or a number )?that you cannot read")


@pytest.fixture
async def client(
    empty_database: Database, ai: ScriptedAi, clock: FixedClock, storage: LocalStorage
) -> AsyncIterator[httpx.AsyncClient]:
    ocr = ScriptedOcr()
    ocr.replies = [OcrPage(SCAN, 0.99)] * 20
    outside = OutsideServices(ai=ai, clock=clock, storage=storage, ocr=ocr)
    async with open_client(empty_database, outside) as client:
        yield client


def jobs_with_the_rule(ai: ScriptedAi) -> dict[str, bool]:
    """Whether the first request of each job has the rule."""
    found: dict[str, bool] = {}
    for request in ai.requests:
        found.setdefault(request.job, RULE.search(json.dumps(request.messages)) is not None)
    return found


async def all_jobs(
    client: httpx.AsyncClient, ai: ScriptedAi, monkeypatch: pytest.MonkeyPatch, page: str | bytes
) -> dict[str, bool]:
    """Reads a PDF of such pages, and goes through a change, the teaching, the quizzes, and an assessment."""

    async def give(client: httpx.AsyncClient, pages: int) -> int:
        return await give_pdf(client, [page] * pages)

    monkeypatch.setattr(review_support, "give_pdf", give)
    ai.scripts["tutor"] = [said()]
    material_id = await review_support.in_review(client, ai)
    await ask_change(client, ai, material_id, declined("No."))
    await client.post(f"/api/materials/{material_id}/teaching/start")
    await start(client, await quizzed_all(client, ai))
    await checks_ended()
    return jobs_with_the_rule(ai)


async def test_the_split_names_the_scan_and_says_not_to_guess(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    await give_pdf(client, ["Cells make energy from food.", PICTURE])

    [split] = [request for request in ai.requests if request.job == "split"]
    instructions = split.messages[0]["content"][-1]["text"]
    assert "Some pages are scans, photos, or pictures: page 2. Never guess" in instructions


JOBS = {
    *("reading_check", "split", "objective_change", "tutor"),
    *("doubt_check", "judge", "question_writer"),
}


@pytest.mark.parametrize(
    ("page", "has_rule"),
    [(PICTURE, True), ("Cells make energy from food.", False)],
    ids=["scan", "text"],
)
async def test_every_instruction_has_the_rule_for_a_scan_and_none_has_it_for_a_text(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
    page: str | bytes,
    has_rule: bool,
) -> None:
    found = await all_jobs(client, ai, monkeypatch, page)

    assert {job: found.get(job) for job in JOBS} == dict.fromkeys(JOBS, has_rule)
