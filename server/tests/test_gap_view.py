import asyncio

import httpx
import pytest
from sqlalchemy import update

from suro import gap
from suro.database import Database
from suro.judge import PLAIN_HINT
from suro.models import MasteryRecord, QuizAnswer
from suro.outside import OutsideServices
from suro.outside.storage import LocalStorage
from tests.gap_support import (
    C1_HINT,
    C2_HINT,
    LATER,
    WITH_GAPS,
    answer_try,
    at_try_question,
    concept_ids,
    quizzed,
    work,
)
from tests.quiz_support import REFUSED, judged, saved_answers, settled, view
from tests.support import FixedClock, HeldAi, ScriptedAi, open_client


async def test_the_results_name_the_gaps_and_suggest_one_with_its_reason(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai)

    shown = await view(client, material_id)

    ids = await concept_ids(client, material_id)
    results = shown["quiz"]["results"]
    assert [(c["state"], c["reason"]) for c in results] == [
        ("not_yet", C1_HINT),
        ("not_yet", C2_HINT),
        ("explained", None),
        ("explained", None),
    ]
    assert [c["can_work"] for c in results] == [True, True, False, False]
    assert [c["tries"] for c in results] == [1, 1, 1, 1]
    # C1 has a probe only: the learner was close.
    assert shown["quiz"]["suggestion"] == {"concept_id": ids["Concept C1"], "because": "close"}
    assert shown["gap"] is None


async def test_the_suggestion_is_the_first_gap_when_none_was_close(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    verdicts = [judged(), judged("reteach", "Wrong."), *WITH_GAPS[2:]]
    material_id = await quizzed(client, ai, verdicts)

    shown = await view(client, material_id)

    ids = await concept_ids(client, material_id)
    assert shown["quiz"]["suggestion"] == {"concept_id": ids["Concept C2"], "because": "first"}


async def test_with_no_tries_left_the_suggestion_names_no_concept(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai)
    async with empty_database.transaction() as db:
        await db.execute(update(MasteryRecord).values(tries=3))

    shown = await view(client, material_id)

    assert shown["quiz"]["suggestion"] == {"concept_id": None, "because": "no_tries_left"}


@pytest.mark.parametrize(
    "text",
    [
        "Your answer does not show mastery of the idea.",
        "This is not MASTERED yet.",
        "You have a gap here.",
        "Two Gaps remain.",
    ],
)
async def test_a_hint_with_the_word_mastery_or_gap_shows_a_fixed_sentence(
    client: httpx.AsyncClient, ai: ScriptedAi, text: str
) -> None:
    material_id = await quizzed(client, ai, [judged("probe", "Not yet.", hint=text)] * 7)

    shown = await view(client, material_id)

    assert shown["quiz"]["results"][0]["reason"] == PLAIN_HINT


async def test_an_old_answer_with_no_hint_shows_its_reason_with_the_same_guard(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    verdicts = [
        judged("probe", "It did not say from what."),
        judged("probe", "That is not mastery."),
        *WITH_GAPS[2:],
    ]
    material_id = await quizzed(client, ai, verdicts)
    # An answer from before the hint.
    async with empty_database.transaction() as db:
        await db.execute(update(QuizAnswer).values(hint=None))

    shown = await view(client, material_id)

    first, second, *_ = shown["quiz"]["results"]
    assert (first["reason"], second["reason"]) == ("It did not say from what.", PLAIN_HINT)


async def test_a_word_that_only_starts_like_gap_is_shown(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai, [judged("probe", "R.", hint="A gaping hole.")] * 7)

    shown = await view(client, material_id)

    assert shown["quiz"]["results"][0]["reason"] == "A gaping hole."


async def test_while_suro_reads_an_answer_of_a_new_try_the_results_stay_and_later_waits(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi()
    held.release.set()
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await at_try_question(client, held)
        held.scripts["judge"] = [judged()]
        held.release.clear()
        held.asked.clear()
        await answer_try(client, material_id, "Less.")
        async with asyncio.timeout(5):
            await held.asked.wait()
        during = await view(client, material_id)
        refused = await client.post(LATER.format(material_id))
        held.release.set()
        after = await settled(client, material_id)

    assert (during["quiz"]["reading"], during["gap"]["answered"]) == (True, True)
    assert [c["state"] for c in during["quiz"]["results"]][:2] == ["not_yet", "not_yet"]
    assert during["quiz"]["results"][0]["unchecked_answers"] == 0
    assert (refused.status_code, refused.json()["detail"]) == (409, gap.STILL_READING)
    assert after["quiz"]["results"][0]["state"] == "explained"


async def test_a_verdict_with_an_empty_hint_shows_the_plain_sentence_and_not_the_reason(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    verdicts = [judged("probe", "The full reason.", hint=" "), *[judged(hint="")] * 6]
    material_id = await quizzed(client, ai, verdicts)

    shown = await view(client, material_id)

    answers = await saved_answers(empty_database)
    assert [a.hint for a in answers[:2]] == [PLAIN_HINT, None]
    assert shown["quiz"]["results"][0]["reason"] == PLAIN_HINT


async def test_a_concept_with_a_question_with_no_verdict_gets_no_new_try(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    # C2: its first question was refused, and its second got a probe. Every other: a move on.
    verdicts = [judged(), REFUSED, judged("probe", "Not yet.", hint="H."), *[judged()] * 4]
    material_id = await quizzed(client, ai, verdicts)

    shown = await view(client, material_id)
    refused = await work(client, material_id, "Concept C2")

    c2 = shown["quiz"]["results"][1]
    assert (c2["state"], c2["can_work"]) == ("not_yet", False)
    assert (refused.status_code, refused.json()["detail"]) == (409, gap.CANNOT_TRY)
    assert shown["quiz"]["suggestion"] == {"concept_id": None, "because": "cannot_ask"}
