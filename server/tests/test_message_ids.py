"""A request with the ID of an earlier one is the same request, so nothing is paid twice."""

import asyncio
import uuid
from typing import Any

import httpx
import pytest

from suro.database import Database
from suro.outside import BROKEN_OFF, OutsideServices
from suro.outside.storage import LocalStorage
from suro.tutor import tutor_reply
from tests.gap_support import (
    EXPLAIN,
    GAP_ANSWERS,
    at_try_question,
    explain,
    in_work,
    later,
    tried,
    try_questions,
    work,
)
from tests.quiz_support import (
    QUIZ_ANSWERS,
    in_quiz,
    judge_requests,
    saved_answers,
    settled,
    until,
    view,
)
from tests.review_support import CHANGE, O1, O2, change_json, declined, in_review
from tests.support import FixedClock, HeldAi, Scripted, ScriptedAi, ai_reply, open_client, refuse
from tests.teaching_support import (
    MESSAGES,
    OFFER,
    START,
    events,
    rated,
    ready_material,
    said,
    started,
    tutor_requests,
)


def new_id() -> str:
    return str(uuid.uuid4())


async def post(
    client: httpx.AsyncClient, path: str, body: dict[str, Any] | None, message_id: str
) -> httpx.Response:
    return await client.post(path, json=body, headers={"Message-Id": message_id})


async def sent_again_during_its_reply(
    database: Database, clock: FixedClock, storage: LocalStorage, rating: Scripted
) -> tuple[HeldAi, httpx.Response, httpx.Response]:
    """Sends one message twice, the second time while Suro rates the first one."""
    held = HeldAi("tutor_rating")
    held.scripts["tutor_rating"] = [rating]
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(database, outside) as client:
        material_id = await started(client, held)
        path, message_id = MESSAGES.format(material_id), new_id()
        first = asyncio.create_task(post(client, path, {"text": "Energy."}, message_id))
        async with asyncio.timeout(5):
            await held.asked.wait()
        second = asyncio.create_task(post(client, path, {"text": "Energy."}, message_id))
        # The second request has the time to be refused or to make a call of its own.
        await asyncio.sleep(0.2)
        held.release.set()
        return held, await first, await second


async def test_a_message_that_arrives_again_gets_the_saved_reply_and_no_ai_call(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor_rating"] = rated("weak")
    material_id = await started(client, ai)
    path, message_id = MESSAGES.format(material_id), new_id()

    first = events(await post(client, path, {"text": "Energy."}, message_id))
    asked = len(ai.requests)
    second = events(await post(client, path, {"text": "Energy."}, message_id))

    assert len(ai.requests) == asked
    assert second == [first[-1]]
    assert first[-1]["teaching"]["message_ids"] == [message_id]
    assert [t["text"] for t in second[-1]["teaching"]["turns"]].count("Energy.") == 1


async def test_a_start_that_arrives_again_opens_nothing_more(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await ready_material(client, ai)
    ai.scripts["tutor"] = [said()]
    path, message_id = START.format(material_id), new_id()

    first = events(await post(client, path, None, message_id))
    second = events(await post(client, path, None, message_id))

    assert len(tutor_requests(ai)) == 1
    assert second == [first[-1]]
    assert first[-1]["teaching"]["message_ids"] == [message_id]


async def test_a_message_that_arrives_again_during_its_reply_waits_for_that_reply(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    [rating] = rated("weak")

    held, first, second = await sent_again_during_its_reply(empty_database, clock, storage, rating)

    assert (first.status_code, second.status_code) == (200, 200)
    assert events(second)[-1] == events(first)[-1]
    assert events(second)[-1]["type"] == "replied"
    assert [r.job for r in tutor_requests(held)] == ["tutor", "tutor_rating", "tutor_move"]


async def test_a_message_whose_reply_failed_can_be_sent_again_with_its_id(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor_rating"] = [ai_reply("", stop_reason="refusal"), *rated("weak")]
    material_id = await started(client, ai)
    path, message_id = MESSAGES.format(material_id), new_id()

    failed = events(await post(client, path, {"text": "Energy."}, message_id))
    after = await view(client, material_id)
    again = events(await post(client, path, {"text": "Energy."}, message_id))

    assert failed[-1]["type"] == "failed"
    # The screen can tell this failure from that of an earlier message.
    assert (after["failure"], after["failed_message_id"]) == (failed[-1]["detail"], message_id)
    assert after["message_ids"] == []
    assert again[-1]["type"] == "replied"
    assert again[-1]["teaching"]["failed_message_id"] is None


async def test_a_quiz_answer_that_arrives_again_is_judged_once(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await in_quiz(client, ai)
    question = (await view(client, material_id))["quiz"]["question"]
    path, message_id = QUIZ_ANSWERS.format(material_id), new_id()
    body = {"question_id": question["id"], "text": "My answer."}

    replies = await asyncio.gather(*(post(client, path, body, message_id) for _ in range(2)))
    await settled(client, material_id)

    assert [reply.status_code for reply in replies] == [200, 200]
    assert len(await saved_answers(empty_database)) == 1
    assert len(judge_requests(ai)) == 1
    assert message_id in replies[1].json()["message_ids"]


@pytest.mark.parametrize("text", [None, "Why food?"])
async def test_an_explanation_that_is_asked_for_again_is_written_once(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, text: str | None
) -> None:
    material_id = await in_work(client, ai)
    ai.scripts["tutor"] = [tried()]
    concept_id = (await view(client, material_id))["gap"]["concept_id"]
    path, message_id = EXPLAIN.format(material_id), new_id()
    body = {"concept_id": concept_id, "text": text}

    first = events(await post(client, path, body, message_id))
    second = events(await post(client, path, body, message_id))

    assert second == [first[-1]]
    assert len(await try_questions(empty_database)) == 1


async def test_an_answer_of_a_try_that_arrives_again_is_judged_once(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await at_try_question(client, ai)
    question_id = (await view(client, material_id))["gap"]["question_id"]
    path, message_id = GAP_ANSWERS.format(material_id), new_id()
    body = {"question_id": question_id, "text": "It makes less."}
    judged_before = len(judge_requests(ai))

    first = await post(client, path, body, message_id)
    await settled(client, material_id)
    second = await post(client, path, body, message_id)

    assert (first.status_code, second.status_code) == (200, 200)
    assert len(judge_requests(ai)) == judged_before + 1
    answers = [a for a in await saved_answers(empty_database) if a.try_question_id is not None]
    assert len(answers) == 1


async def test_two_messages_with_the_same_words_and_two_ids_are_two_messages(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor_rating"] = rated("weak")
    material_id = await started(client, ai)
    path = MESSAGES.format(material_id)

    await post(client, path, {"text": "Energy."}, new_id())
    last = events(await post(client, path, {"text": "Energy."}, new_id()))

    assert [t["text"] for t in last[-1]["teaching"]["turns"]].count("Energy.") == 2


async def test_a_change_of_the_objectives_that_arrives_again_makes_one_call(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi("objective_change")
    held.scripts["objective_change"] = [ai_reply(change_json(O1, O2))]
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await in_review(client, held)
        path, message_id = CHANGE.format(material_id), new_id()
        body = {"text": "Leave out the last one."}
        first = asyncio.create_task(post(client, path, body, message_id))
        async with asyncio.timeout(5):
            await held.asked.wait()
        during = await post(client, path, body, message_id)
        held.release.set()
        await first
        after = await post(client, path, body, message_id)

    # The screen knows its own request by the ID, whatever another tab asked for meanwhile.
    assert during.json()["change"] == {
        "state": "running",
        "message_ids": [message_id],
        "reason": None,
    }
    assert after.json()["change"]["state"] == "changed"
    assert held.jobs().count("objective_change") == 1


async def test_a_change_with_a_new_id_makes_a_call_of_its_own(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["objective_change"] = [ai_reply(change_json(O1, O2))]
    material_id = await in_review(client, ai)
    path, body = CHANGE.format(material_id), {"text": "Leave out the last one."}

    for message_id in (new_id(), new_id()):
        await post(client, path, body, message_id)

    assert ai.jobs().count("objective_change") == 2


async def test_a_message_that_arrives_again_after_the_save_waits_until_suro_is_done(
    client: httpx.AsyncClient, ai: ScriptedAi, monkeypatch: pytest.MonkeyPatch
) -> None:
    ai.scripts["tutor_rating"] = rated("weak")
    material_id = await started(client, ai)
    real, failures = tutor_reply.end_step, [refuse]
    # The turns are saved, and the step ends only at the second try, a second later.
    monkeypatch.setattr(
        tutor_reply, "end_step", lambda *args: (failures.pop() if failures else real)(*args)
    )
    path, message_id = MESSAGES.format(material_id), new_id()
    first = asyncio.create_task(post(client, path, {"text": "Energy."}, message_id))
    await until(lambda: not failures)
    during = await view(client, material_id)

    again = events(await post(client, path, {"text": "Energy."}, message_id))
    await first

    assert (during["message_ids"], during["writing"]) == ([message_id], True)
    assert again[-1]["type"] == "replied"
    # Otherwise Suro refuses the learner's next message.
    assert again[-1]["teaching"]["writing"] is False


async def test_a_message_that_waits_for_a_reply_that_fails_gets_the_reason(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    refusal = ai_reply("", stop_reason="refusal")

    held, first, second = await sent_again_during_its_reply(empty_database, clock, storage, refusal)

    assert events(first)[-1]["type"] == "failed"
    assert events(second) == [events(first)[-1]]
    assert held.jobs().count("tutor_rating") == 1


async def test_a_change_that_arrives_again_after_that_of_another_tab_makes_no_call(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["objective_change"] = [
        ai_reply(declined("Not there.")),
        ai_reply(change_json(O1, O2)),
    ]
    material_id = await in_review(client, ai)
    path, mine, of_another_tab = CHANGE.format(material_id), new_id(), new_id()
    await post(client, path, {"text": "Add fusion."}, mine)
    await post(client, path, {"text": "Leave out the last one."}, of_another_tab)

    again = await post(client, path, {"text": "Add fusion."}, mine)

    assert again.status_code == 202
    assert ai.jobs().count("objective_change") == 2
    assert again.json()["change"]["state"] == "changed"


async def test_the_view_has_the_message_that_suro_answers_and_then_the_one_whose_reply_failed(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi("tutor_rating")
    held.scripts["tutor_rating"] = [ai_reply("", stop_reason="refusal"), *rated("weak")]
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await started(client, held)
        path, ids, seen = MESSAGES.format(material_id), [new_id(), new_id()], []
        for text, message_id in zip(["Energy.", "Food."], ids, strict=True):
            held.asked.clear()
            held.release.clear()
            sending = asyncio.create_task(post(client, path, {"text": text}, message_id))
            async with asyncio.timeout(5):
                await held.asked.wait()
            seen.append(shown_messages(await view(client, material_id)))
            held.release.set()
            await sending
            seen.append(shown_messages(await view(client, material_id)))

    assert seen == [
        (ids[0], "Energy.", None, None),
        (None, None, ids[0], "Energy."),
        # The next reply starts, and the failed message goes.
        (ids[1], "Food.", None, None),
        (None, None, None, None),
    ]


def shown_messages(shown: dict[str, Any]) -> tuple[str | None, ...]:
    return (
        shown["writing_message_id"],
        shown["writing_message"],
        shown["failed_message_id"],
        shown["failed_message"],
    )


async def test_a_reply_to_a_request_with_no_text_has_no_message(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi("tutor")
    held.scripts["tutor"] = [ai_reply("", stop_reason=BROKEN_OFF)]
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id, message_id = await ready_material(client, held), new_id()
        starting = asyncio.create_task(post(client, START.format(material_id), None, message_id))
        async with asyncio.timeout(5):
            await held.asked.wait()
        during = await view(client, material_id)
        held.release.set()
        await starting
        after = await view(client, material_id)

    assert (during["writing"], shown_messages(during)) == (True, (None, None, None, None))
    assert after["failure"] is not None
    assert shown_messages(after) == (None, None, message_id, None)


async def test_what_was_unclear_comes_back_only_for_its_own_concept(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_work(client, ai)
    ai.scripts["tutor"] = [ai_reply("", stop_reason=BROKEN_OFF)]

    await explain(client, material_id, "Why food?")

    seen = [(await view(client, material_id))["failed_message"]]
    await later(client, material_id)
    seen.append((await view(client, material_id))["failed_message"])
    await work(client, material_id, "Concept C2")
    seen.append((await view(client, material_id))["failed_message"])
    await later(client, material_id)
    await work(client, material_id, "Concept C1")
    seen.append((await view(client, material_id))["failed_message"])
    assert seen == ["Why food?", None, None, "Why food?"]


async def test_a_failed_message_to_the_tutor_does_not_come_back_in_the_quiz(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor_rating"] = [
        *rated("strong", "strong"),
        ai_reply("", stop_reason="refusal"),
    ]
    material_id = await started(client, ai)
    path = MESSAGES.format(material_id)
    for text in ("One.", "Two.", "Three."):
        await post(client, path, {"text": text}, new_id())
    before = await view(client, material_id)

    await client.post(OFFER.format(material_id), json={"accept": True})

    after = await view(client, material_id)
    assert (before["state"], before["failed_message"]) == ("offer_open", "Three.")
    assert (after["state"], after["failed_message"]) == ("quiz", None)
