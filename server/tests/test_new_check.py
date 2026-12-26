"""A new check of one concept after the final assessment: see ADR 0029."""

import asyncio
from datetime import timedelta
from typing import Any

import httpx

from suro.outside import AiReply
from tests.assessment_support import (
    answer_on,
    assessed,
    concepts_asked,
    new_try,
    quizzed_all,
    reply_to,
    take_part,
    writer_requests,
    written,
)
from tests.gap_support import work
from tests.quiz_support import REFUSED, view
from tests.refusal_support import again, concept_of
from tests.support import FixedClock, ScriptedAi, ai_reply
from tests.teaching_support import events

CHECK = "/api/materials/{}/assessment/check"
SESSIONS = "/api/materials"


async def ask_check(
    client: httpx.AsyncClient, material_id: int, name: str, **kw: Any
) -> httpx.Response:
    concept_id = concept_of(await view(client, material_id), name)["id"]
    return await client.post(CHECK.format(material_id), json={"concept_id": concept_id}, **kw)


async def check(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    clock: FixedClock,
    material_id: int,
    name: str,
    *verdicts: str | AiReply,
    asks: tuple[str, ...] = ("use",),
    numbers: tuple[int, ...] = (3, 4),
) -> tuple[list[str], dict[str, Any]]:
    """The learner asks for a new check of the concept, and answers its questions."""
    ai.scripts["question_writer"] = [written({name: list(asks)}, numbers)]
    response = await ask_check(client, material_id, name)
    assert response.status_code == 200, response.text
    [event] = events(response)
    assert event["type"] == "replied", event
    asked, shown = await answer_on(client, ai, material_id, event["teaching"], *verdicts)
    clock.time += timedelta(minutes=1)
    return asked, shown


def can_check(shown: dict[str, Any]) -> list[str]:
    return [
        c["name"].removeprefix("Concept ")
        for o in shown["objectives"]
        for c in o["concepts"]
        if c["can_check"]
    ]


async def is_complete(client: httpx.AsyncClient) -> bool:
    [session] = (await client.get(SESSIONS)).json()
    return session["complete"]


async def completed(client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock) -> int:
    material_id = await quizzed_all(client, ai)
    shown = await assessed(client, ai, clock, material_id)
    assert shown["assessment"]["complete"] is True
    return material_id


async def test_a_complete_session_offers_a_new_check_of_each_concept_and_keeps_its_conversation(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai)
    clock.time += timedelta(minutes=1)
    _, shown = await take_part(client, ai, material_id)
    # The final assessment is not over yet.
    assert can_check(shown) == []
    clock.time += timedelta(minutes=1)
    _, before = await take_part(client, ai, material_id)
    clock.time += timedelta(minutes=1)
    assert can_check(before) == ["C1", "C2", "C3", "C4"]

    asked, shown = await check(client, ai, clock, material_id, "C1")

    assert asked == ["New use question 3 on C1?"]
    # The whole conversation still shows, with the question and the answer of the check after it.
    turns = before["turns"]
    assert (shown["turns"][: len(turns)], len(shown["turns"])) == (turns, len(turns) + 2)
    assert (shown["assessment"]["complete"], can_check(shown)) == (True, ["C1", "C2", "C3", "C4"])


async def test_a_gap_in_a_new_check_makes_the_session_in_progress_until_a_new_try_closes_it(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await completed(client, ai, clock)
    ai.scripts["question_writer"] = [written({"C1": ["use"]}, (3, 4))]
    [event] = events(await ask_check(client, material_id, "C1"))
    during = event["teaching"]
    assert during["assessment"]["check_on"] == "Concept C1"
    # Only a new gap changes the session, and not the open question.
    assert (during["state"], during["assessment"]["complete"]) == ("assessment", True)
    assert (concept_of(during, "C1")["state"], await is_complete(client)) == ("explained", True)

    _, shown = await answer_on(client, ai, material_id, during, "reteach")
    clock.time += timedelta(minutes=1)
    c1 = concept_of(shown, "C1")
    assert (c1["state"], c1["reason"], c1["can_work"]) == ("not_yet", "Hint: reteach.", True)
    assert (shown["assessment"]["complete"], await is_complete(client)) == (False, False)
    assert (shown["assessment"]["check_on"], shown["assessment"]["objective"]) == (None, None)
    # Work on the gap comes first, and no other concept gets a check before the session is complete.
    assert can_check(shown) == []

    worked = (await work(client, material_id, "Concept C1")).json()
    assert worked["gap"]["try_number"] == 2
    shown = await new_try(client, ai, material_id, "move_on")
    assert (shown["assessment"]["complete"], await is_complete(client)) == (True, True)


async def test_a_new_check_follows_the_rules_of_the_final_assessment(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await completed(client, ai, clock)
    before = len(ai.requests)

    asked, shown = await check(
        client, ai, clock, material_id, "C2", "probe", "move_on", asks=("use", "why")
    )

    # Two questions for a procedure, and one more after the probe, with one call of the writer.
    assert asked == [
        "New use question 3 on C2?",
        "New why question 3 on C2?",
        "New use question 4 on C2?",
    ]
    assert concept_of(shown, "C2")["state"] == "explained"
    new = [r for r in ai.requests[before:] if r.job == "question_writer"]
    [request] = new
    text = request.messages[0]["content"][-1]["text"]
    [listed] = concepts_asked(text)
    assert (listed["name"], listed["questions_to_write"]) == ("Concept C2", {"use": 2, "why": 2})
    # It reads each earlier question, so that it asks none again.
    assert "New use question 1 on C2?" in text


async def test_when_the_tries_are_used_up_a_new_check_gives_a_way_on(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai)
    shown = await assessed(client, ai, clock, material_id, "reteach")
    assert can_check(shown) == []
    await work(client, material_id, "Concept C1")
    await new_try(client, ai, material_id, "reteach")
    await new_try(client, ai, material_id, "reteach", "All of it.")
    clock.time += timedelta(minutes=1)
    shown = (await client.post(f"/api/materials/{material_id}/gap/later")).json()
    assert (can_check(shown), concept_of(shown, "C1")["can_work"]) == (["C1"], True)

    # A gap in the check gives two new tries again.
    _, shown = await check(client, ai, clock, material_id, "C1", "reteach")
    assert (concept_of(shown, "C1")["tries"], can_check(shown)) == (1, [])
    worked = (await work(client, material_id, "Concept C1")).json()
    assert (worked["state"], worked["gap"]["try_number"]) == ("gap_unclear", 2)
    await new_try(client, ai, material_id, "reteach")
    await new_try(client, ai, material_id, "reteach", "All of it.")
    clock.time += timedelta(minutes=1)
    await client.post(f"/api/materials/{material_id}/gap/later")

    # A move on in the check closes the concept.
    _, shown = await check(client, ai, clock, material_id, "C1", numbers=(5, 6))
    assert (concept_of(shown, "C1")["state"], shown["assessment"]["complete"]) == (
        "explained",
        True,
    )


async def test_a_part_that_no_verdict_covers_gets_a_new_check_after_the_other_part_is_closed(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    # "use" gets two refused verdicts, and "why" gets a reteach.
    material_id = await quizzed_all(client, ai)
    clock.time += timedelta(minutes=1)
    asked, shown = await take_part(client, ai, material_id, "move_on", REFUSED, "reteach", REFUSED)
    assert (len(asked), concept_of(shown, "C2")["state"]) == (4, "not_yet")
    clock.time += timedelta(minutes=1)
    await take_part(client, ai, material_id)
    clock.time += timedelta(minutes=1)
    await work(client, material_id, "Concept C2")
    shown = await new_try(client, ai, material_id, "move_on")
    # Suro never checked how the learner uses it.
    c2 = concept_of(shown, "C2")
    assert (c2["state"], c2["can_work"], c2["can_check"]) == ("not_yet", False, True)

    clock.time += timedelta(minutes=1)
    _, shown = await check(client, ai, clock, material_id, "C2", asks=("use", "why"))

    assert shown["assessment"]["complete"] is True


async def test_a_refused_check_makes_the_concept_unavailable_and_it_can_be_tried_again(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await completed(client, ai, clock)
    ai.scripts["question_writer"] = [REFUSED]
    [failed] = events(await ask_check(client, material_id, "C1"))
    assert failed["type"] == "failed"
    shown = await view(client, material_id)
    c1 = concept_of(shown, "C1")
    assert (c1["state"], c1["can_try_again"], c1["can_check"]) == ("unavailable", True, False)
    assert shown["assessment"]["complete"] is True

    ai.scripts["question_writer"] = [written({"C1": ["use"]}, (3, 4))]
    [event] = [e for e in await again(client, material_id, "C1") if e["type"] == "replied"]
    assert event["teaching"]["assessment"]["check_on"] == "Concept C1"
    _, shown = await answer_on(client, ai, material_id, event["teaching"])

    assert concept_of(shown, "C1")["state"] == "explained"


async def test_a_second_refused_verdict_in_a_check_ends_it_and_leaves_the_concept_unavailable(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await completed(client, ai, clock)

    asked, shown = await check(client, ai, clock, material_id, "C1", REFUSED, REFUSED)

    assert len(asked) == 2
    assert (concept_of(shown, "C1")["state"], shown["state"]) == ("unavailable", "results")
    # Another concept can still get a check.
    _, shown = await check(client, ai, clock, material_id, "C2", asks=("use", "why"))
    assert (shown["state"], concept_of(shown, "C2")["state"]) == ("results", "explained")
    ai.scripts["question_writer"] = [written({"C1": ["use"]}, (5,))]
    [event] = [e for e in await again(client, material_id, "C1") if e["type"] == "replied"]
    _, shown = await answer_on(client, ai, material_id, event["teaching"])
    assert concept_of(shown, "C1")["state"] == "explained"


async def test_a_failed_check_changes_nothing_and_can_be_asked_again(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await completed(client, ai, clock)
    ai.scripts["question_writer"] = [ai_reply("no json")]
    [failed] = events(await ask_check(client, material_id, "C1"))
    assert failed["type"] == "failed"
    shown = await view(client, material_id)
    assert (shown["assessment"]["complete"], can_check(shown)[0]) == (True, "C1")

    asked, _ = await check(client, ai, clock, material_id, "C1")

    assert asked == ["New use question 3 on C1?"]


async def test_two_checks_at_once_and_a_repeated_check_are_paid_once(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await completed(client, ai, clock)
    ai.scripts["question_writer"] = [written({"C1": ["use"]}, (3, 4))]
    before = len(writer_requests(ai))
    header = {"Message-ID": "6f3c1f5e-6a8b-4a55-9a55-0a4f3f2f1c11"}

    both = await asyncio.gather(
        ask_check(client, material_id, "C1", headers=header),
        ask_check(client, material_id, "C3"),
    )
    assert sorted(r.status_code for r in both) == [200, 409]
    if both[0].status_code == 200:
        repeated = await ask_check(client, material_id, "C1", headers=header)
        assert repeated.status_code == 200

    assert len(writer_requests(ai)) == before + 1


async def test_a_check_is_refused_while_a_question_is_open_or_before_the_concept_can_get_one(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai)
    early = await ask_check(client, material_id, "C1")
    assert early.status_code == 409
    shown = await assessed(client, ai, clock, material_id)
    assert shown["assessment"]["complete"] is True
    ai.scripts["question_writer"] = [written({"C1": ["use"]}, (3, 4))]
    assert (await ask_check(client, material_id, "C1")).status_code == 200
    before = len(ai.requests)

    assert (await ask_check(client, material_id, "C2")).status_code == 409
    assert (await reply_to(client, material_id)).status_code == 200
    assert [r.job for r in ai.requests[before:]].count("question_writer") == 0


async def test_a_session_with_a_new_try_after_the_final_assessment_can_be_deleted(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_all(client, ai)
    await assessed(client, ai, clock, material_id, "reteach")
    await work(client, material_id, "Concept C1")
    await new_try(client, ai, material_id, "move_on")
    await check(client, ai, clock, material_id, "C1")

    deleted = await client.delete(f"/api/materials/{material_id}")

    assert (deleted.status_code, (await client.get(SESSIONS)).json()) == (200, [])
