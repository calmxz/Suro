""" "Try again" on a concept that Suro could not explain."""

from datetime import timedelta

import httpx
import pytest

from suro.database import Database
from suro.gap import gap
from suro.outside import BROKEN_OFF, OutsideServices
from suro.outside.storage import LocalStorage
from tests.gap_support import take_break, tried
from tests.objective_support import know, take_quiz
from tests.quiz_support import QUIZ_START, REFUSED, answer, judged, ready, settled, view
from tests.refusal_support import (
    AGAIN,
    again,
    ask_again,
    can_try_again,
    concept_of,
    quiz_questions,
    quizzed_but_c1,
    states,
    taught_but_c1,
)
from tests.review_support import in_review
from tests.support import FixedClock, HeldAi, ScriptedAi, ai_reply, ledger_lines, open_client
from tests.teaching_support import (
    OFFER,
    handoff,
    note_of,
    rated,
    said,
    send,
    start_ended,
    tutor_requests,
)


async def test_try_again_before_the_quiz_teaches_the_concept_and_its_question_joins_the_quiz(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await taught_but_c1(client, ai)
    ai.scripts["tutor"] = [said("Here is C1.")]
    assert can_try_again(await view(client, material_id)) == ["C1"]

    shown = (await again(client, material_id, "C1"))[-1]["teaching"]

    assert (shown["state"], shown["turns"][-1]["text"]) == ("teaching", "Here is C1.")
    assert states(shown) == ["not_asked", "not_asked"]
    assert 'Explain "Concept C1" now' in note_of(tutor_requests(ai)[-1])
    # A strong answer ends it, and C2 is not taught a second time.
    ended = (await send(client, material_id, "Strong."))[-1]["teaching"]
    assert ended["state"] == "ended"
    assert "the quiz is the next step" in note_of(tutor_requests(ai)[-1])
    assert await quiz_questions(client, material_id) == [
        "Question 1 on C1?",
        "Question 1 on C2?",
        "Question 2 on C2?",
    ]


async def test_try_again_after_the_quiz_asks_only_the_saved_questions_of_that_concept(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_but_c1(client, ai)
    ai.scripts["tutor"] = [said("Here is C1.")]

    teaching = (await again(client, material_id, "C1"))[-1]["teaching"]
    # The next objective waits.
    assert (teaching["state"], teaching["next"]) == ("teaching", None)
    ended = (await send(client, material_id, "Strong."))[-1]["teaching"]
    assert (ended["state"], ended["next"]) == ("ended", None)
    quiz = (await client.post(QUIZ_START.format(material_id))).json()

    assert (quiz["state"], quiz["turns"][-1]["text"]) == ("quiz", "Question 1 on C1?")
    # The learner has seen the result of C2.
    assert states(quiz) == ["not_asked", "explained"]
    await answer(client, material_id, "Energy.")
    after = await settled(client, material_id)
    assert (after["state"], states(after)) == ("results", ["explained", "explained"])
    assert after["next"]["title"] == "Objective O2"


async def test_while_suro_reads_the_quiz_after_try_again_the_other_results_stay(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi("judge")
    held.release.set()
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await quizzed_but_c1(client, held)
        held.scripts["tutor"] = [said("Here is C1.")]
        await again(client, material_id, "C1")
        await send(client, material_id, "Strong.")
        await client.post(QUIZ_START.format(material_id))
        held.release.clear()

        await answer(client, material_id, "Energy.")
        during = await view(client, material_id)
        held.release.set()
        after = await settled(client, material_id)

    assert during["quiz"]["reading"] is True
    assert [c["state"] for c in during["quiz"]["results"]] == ["not_asked", "explained"]
    assert states(during) == ["not_asked", "explained"]
    assert states(after) == ["explained", "explained"]


async def test_no_verdict_shows_before_the_quiz_on_a_concept_of_an_earlier_objective_is_over(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi("judge")
    held.release.set()
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        # Suro explains C1, and not C2, which has two quiz questions.
        held.scripts |= {
            "tutor": [said("Here is C1.")],
            "tutor_rating": rated("strong"),
            "tutor_move": [REFUSED, said("Done.", asks=False)],
            "judge": [judged()],
        }
        material_id = await in_review(client, held)
        await start_ended(client, material_id)
        await send(client, material_id, "Strong.")
        await quiz_questions(client, material_id)
        await know(client, material_id, "O2")
        await take_quiz(client, material_id)
        held.scripts["tutor"] = [said("Here is C2.")]
        await again(client, material_id, "C2")
        await send(client, material_id, "Strong.")
        await client.post(QUIZ_START.format(material_id))
        await answer(client, material_id, "First.")
        between = await settled(client, material_id)
        held.release.clear()

        await answer(client, material_id, "Second.")
        during = await view(client, material_id)
        held.release.set()
        after = await settled(client, material_id)

    shown = [concept_of(v, "C2") for v in (between, during, after)]
    assert [(c["state"], c["move_ons"]) for c in shown] == [
        ("not_asked", 0),
        ("not_asked", 0),
        ("explained", 2),
    ]


async def test_a_weak_answer_after_try_again_stays_on_the_concept(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_but_c1(client, ai)
    ai.scripts["tutor"] = [said("Here is C1.")]
    await again(client, material_id, "C1")
    ai.scripts["tutor_rating"] = rated("weak")
    ai.scripts["tutor_move"] = [said("Another way.")]

    shown = (await send(client, material_id, "Weak."))[-1]["teaching"]

    assert shown["state"] == "teaching"
    assert 'explain "Concept C1" again' in note_of(tutor_requests(ai)[-1])


async def test_a_concept_that_is_refused_again_stays_unavailable_and_can_be_tried_once_more(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await quizzed_but_c1(client, ai)
    before = await view(client, material_id)
    ai.scripts["tutor"] = [REFUSED, said("Here is C1.")]

    failed = await again(client, material_id, "C1")
    after = await view(client, material_id)
    passed = await again(client, material_id, "C1")

    assert failed[-1] == {
        "type": "failed",
        "detail": "Suro cannot explain this concept now. You can try again later.",
    }
    assert after == before | {"failure": failed[-1]["detail"]}
    assert passed[-1]["type"] == "replied"
    steps = [line.after_refusal for line in await ledger_lines(empty_database, "tutor")]
    assert steps.count("concept_unavailable") == 2


async def test_try_again_never_expires_and_works_from_a_later_objective(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_but_c1(client, ai)
    await know(client, material_id, "O2")
    during = await view(client, material_id)
    refused = await ask_again(client, material_id, "C1")
    await take_quiz(client, material_id)
    await take_break(client, material_id)
    clock.time += timedelta(days=30)
    on_break = await view(client, material_id)
    ai.scripts["tutor"] = [said("Here is C1.")]

    teaching = (await again(client, material_id, "C1"))[-1]["teaching"]
    await send(client, material_id, "Strong.")
    assert await quiz_questions(client, material_id) == ["Question 1 on C1?"]
    after = await view(client, material_id)

    # A question of O2 was open.
    assert can_try_again(during) == []
    assert (refused.status_code, refused.json()["detail"]) == (409, gap.QUESTION_OPEN)
    assert can_try_again(on_break) == ["C1"]
    assert teaching["state"] == "teaching"
    # The learner is between O2 and O3 again, as before.
    assert after["state"] == "on_break"
    assert after["next"]["title"] == "Objective O3"
    assert concept_of(after, "C1")["state"] == "explained"


async def test_try_again_on_an_objective_of_which_suro_could_explain_nothing_brings_its_quiz(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await in_review(client, ai)
    ai.scripts["tutor"] = [REFUSED]
    ai.scripts["judge"] = [judged()]
    ai.scripts["tutor_rating"] = rated("strong")
    ai.scripts["tutor_move"] = [said("All done.", asks=False)]
    await start_ended(client, material_id)
    await know(client, material_id, "O2")
    await take_quiz(client, material_id)
    assert can_try_again(await view(client, material_id)) == ["C1", "C2"]
    clock.time += timedelta(minutes=1)
    ai.scripts["tutor"] = [said("Here is C2.")]

    await again(client, material_id, "C2")
    ended = (await send(client, material_id, "Strong."))[-1]["teaching"]

    # The learner stays with C2 until its quiz is over, and then goes back to where they were.
    assert (ended["state"], ended["next"]) == ("ended", None)
    assert await quiz_questions(client, material_id) == ["Question 1 on C2?", "Question 2 on C2?"]
    after = await view(client, material_id)
    assert (after["state"], after["next"]["title"]) == ("results", "Objective O3")
    assert states(after) == ["unavailable", "explained"]
    assert can_try_again(after) == ["C1"]


async def test_after_try_again_on_the_current_objective_with_nothing_explained_its_quiz_comes(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai)
    ai.scripts["tutor"] = [REFUSED, REFUSED, said("Here is C1.")]
    ai.scripts["tutor_rating"] = rated("strong")
    ai.scripts["tutor_move"] = [said("All done.", asks=False)]
    before = (await start_ended(client, material_id))[-1]["teaching"]

    await again(client, material_id, "C1")
    ended = (await send(client, material_id, "Strong."))[-1]["teaching"]

    assert before["next"]["title"] == "Objective O2"
    assert (ended["state"], ended["next"]) == ("ended", None)
    # Before that quiz, the learner can also try the other concept.
    assert can_try_again(ended) == ["C2"]
    assert await quiz_questions(client, material_id) == ["Question 1 on C1?"]


async def test_try_again_does_not_move_the_teaching_of_the_objective(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    # The learner took the quiz early, before Suro explained C4.
    ai.scripts["tutor"] = [REFUSED, said()]
    material_id = await ready(client, ai)
    await send(client, material_id, "Strong.")
    await send(client, material_id, "Strong.")
    await client.post(OFFER.format(material_id), json={"accept": True})
    await take_quiz(client, material_id)
    ai.scripts["tutor"] = [said("Here is C1.")]

    await again(client, material_id, "C1")
    shown = (await send(client, material_id, "Strong."))[-1]["teaching"]

    assert shown["state"] == "ended"
    assert await quiz_questions(client, material_id) == ["Question 1 on C1?"]


async def test_try_again_is_refused_while_a_practice_question_is_open_and_for_other_concepts(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [REFUSED, said()]
    material_id = await in_review(client, ai)
    await start_ended(client, material_id)
    calls = len(ai.requests)

    during = await ask_again(client, material_id, "C1")

    assert (during.status_code, during.json()["detail"]) == (409, gap.QUESTION_OPEN)
    assert can_try_again(await view(client, material_id)) == []
    assert len(ai.requests) == calls


@pytest.mark.parametrize("name", ["C2", "C5"])
async def test_a_concept_that_was_not_refused_cannot_be_tried_again(
    client: httpx.AsyncClient, ai: ScriptedAi, name: str
) -> None:
    material_id = await quizzed_but_c1(client, ai)

    refused = await ask_again(client, material_id, name)

    assert (refused.status_code, refused.json()["detail"]) == (409, gap.CANNOT_TRY_AGAIN)


async def test_try_again_that_arrives_again_with_its_id_makes_no_second_call(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_but_c1(client, ai)
    ai.scripts["tutor"] = [said("Here is C1.")]
    concept_id = concept_of(await view(client, material_id), "C1")["id"]
    headers = {"Message-Id": "5f0c1c1e-3a3c-4a55-9d0e-0d6a4a1f9a11"}
    calls = ai.jobs().count("tutor")

    for _ in range(2):
        replied = await client.post(
            AGAIN.format(material_id),
            json={"concept_id": concept_id},
            headers=headers,
        )
        assert '"replied"' in replied.text

    assert ai.jobs().count("tutor") == calls + 1


async def test_after_a_pause_the_handoff_says_which_concept_try_again_teaches(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await quizzed_but_c1(client, ai)
    ai.scripts["tutor"] = [said("Here is C1.")]
    await again(client, material_id, "C1")
    clock.time += timedelta(hours=1)

    await send(client, material_id, "Hello.")

    text = handoff(tutor_requests(ai)[-1])
    assert 'You teach the concept "Concept C1" now. Suro could not explain it before.' in text


async def test_a_try_again_that_breaks_off_leaves_the_concept_unavailable(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_but_c1(client, ai)
    ai.scripts["tutor"] = [ai_reply("", stop_reason=BROKEN_OFF)]

    failed = await again(client, material_id, "C1")

    assert failed[-1]["detail"] == "Suro's reply broke off. Try again."
    assert concept_of(await view(client, material_id), "C1")["state"] == "unavailable"


async def test_a_concept_that_the_learner_knows_gets_a_new_question_and_no_teaching(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai)
    ai.scripts["judge"] = [REFUSED, judged()]
    await know(client, material_id, "O1")
    await take_quiz(client, material_id)
    ai.scripts["tutor"] = [REFUSED, tried()]

    await again(client, material_id, "C1")
    unavailable = await view(client, material_id)
    passed = (await again(client, material_id, "C1"))[-1]["teaching"]

    assert states(unavailable) == ["unavailable", "explained"]
    assert passed["state"] == "gap_question"
