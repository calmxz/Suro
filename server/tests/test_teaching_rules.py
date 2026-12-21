import httpx

from suro import teaching
from tests.support import ScriptedAi
from tests.teaching_support import (
    MESSAGES,
    OFFER,
    TEACHING,
    note_of,
    rated,
    said,
    send,
    started,
    tutor_requests,
)


async def test_after_a_weak_answer_the_next_note_stays_on_the_concept(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [said()]
    ai.scripts["tutor_rating"] = rated("weak", "strong")
    ai.scripts["tutor_move"] = [said()]
    material_id = await started(client, ai)

    await send(client, material_id, "A weak answer.")
    await send(client, material_id, "Another answer.")

    weak, rating, after = tutor_requests(ai)[2:]
    assert 'explain "Concept C1" again in a different way' in note_of(weak)
    assert 'practice question on "Concept C1"' in note_of(rating)
    assert 'go on: explain the next concept, "Concept C2"' in note_of(after)


async def test_after_a_strong_answer_code_goes_on_to_the_next_concept(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [said()]
    ai.scripts["tutor_rating"] = rated("strong", "weak")
    ai.scripts["tutor_move"] = [said()]
    material_id = await started(client, ai)

    await send(client, material_id, "A strong answer.")
    await send(client, material_id, "Another answer.")

    assert '"Concept C2" again in a different way' in note_of(tutor_requests(ai)[-1])


async def test_a_rating_of_a_message_with_no_open_practice_question_does_not_count(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [said(asks=False), said(rating="strong")]
    ai.scripts["tutor_rating"] = rated("weak")
    ai.scripts["tutor_move"] = [said()]
    material_id = await started(client, ai)

    await send(client, material_id, "A question of mine.")
    await send(client, material_id, "Another question.")

    first, second, _ = tutor_requests(ai)[1:]
    assert note_of(first).startswith(
        'Suro: Respond to the message above, and stay on the concept "Concept C1".'
    )
    assert '"Concept C1"' in note_of(second)


async def test_two_strong_answers_in_a_row_open_the_offer_of_the_quiz_once(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [said()]
    ai.scripts["tutor_rating"] = rated("strong")
    ai.scripts["tutor_move"] = [said()]
    material_id = await started(client, ai)

    one = await send(client, material_id, "Strong.")
    two = await send(client, material_id, "Strong.")
    declined = await client.post(OFFER.format(material_id), json={"accept": False})
    three = await send(client, material_id, "Strong.")

    assert [one[-1]["state"], two[-1]["state"]] == ["teaching", "offer_open"]
    assert declined.json()["state"] == "teaching"
    assert three[-1]["state"] == "teaching"


async def test_a_weak_answer_between_two_strong_answers_brings_no_offer(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [said()]
    ai.scripts["tutor_rating"] = rated("strong", "weak", "strong")
    ai.scripts["tutor_move"] = [said()]
    material_id = await started(client, ai)

    states = [(await send(client, material_id, "An answer."))[-1]["state"] for _ in range(3)]

    assert states == ["teaching", "teaching", "teaching"]


async def test_accepting_the_offer_starts_the_quiz_and_refuses_a_later_message(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [said()]
    ai.scripts["tutor_rating"] = rated("strong")
    ai.scripts["tutor_move"] = [said()]
    material_id = await started(client, ai)
    await send(client, material_id, "Strong.")
    await send(client, material_id, "Strong.")
    asked = len(ai.requests)

    accepted = await client.post(OFFER.format(material_id), json={"accept": True})
    later = await client.post(MESSAGES.format(material_id), json={"text": "More."})
    again = await client.post(OFFER.format(material_id), json={"accept": True})

    assert accepted.json()["state"] == "quiz"
    assert accepted.json()["turns"][-1] == {"role": "tutor", "text": "Question 1 on C1?"}
    assert (later.status_code, later.json()["detail"]) == (409, teaching.QUIZ_STARTED)
    assert again.status_code == 409
    assert len(ai.requests) == asked


async def test_the_teaching_ends_when_every_concept_is_taught(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [said()]
    ai.scripts["tutor_rating"] = rated("weak", "strong")
    ai.scripts["tutor_move"] = [said()]
    material_id = await started(client, ai)
    await send(client, material_id, "Weak.")
    states = [(await send(client, material_id, "Strong."))[-1]["state"] for _ in range(4)]
    offer = await client.post(OFFER.format(material_id), json={"accept": False})

    assert states == ["teaching", "offer_open", "offer_open", "ended"]
    assert (offer.status_code, offer.json()["detail"]) == (409, teaching.NO_OFFER)
    assert "every concept of this objective is taught" in note_of(tutor_requests(ai)[-1])
    assert (await client.get(TEACHING.format(material_id))).json()["state"] == "ended"
