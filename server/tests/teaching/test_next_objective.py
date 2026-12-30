"""After the quiz of an objective, the next one opens in the learner's order."""

import asyncio
from datetime import timedelta

import httpx
import pytest
from sqlalchemy.exc import DBAPIError

from suro.database import Database
from suro.models import TutorConversation
from suro.outside import BROKEN_OFF, OutsideServices
from suro.outside.storage import LocalStorage
from suro.teaching import teaching
from suro.tutor import tutor
from tests.gap_support import answer_try, explain, later, work
from tests.objective_support import know, quizzed_known, take_quiz
from tests.quiz_support import QUESTIONS, answer, in_quiz, judged, ready, settled, view
from tests.review_support import id_of, in_review, material, order, remove
from tests.support import (
    FixedClock,
    HeldAi,
    ScriptedAi,
    ai_reply,
    concept,
    objective,
    open_client,
    refuse,
    split_json,
)
from tests.teaching_support import (
    OFFER,
    START,
    events,
    note_of,
    rated,
    rows,
    said,
    sample,
    send,
    start_ended,
    started,
    tutor_requests,
)


def taught_objective(ai: ScriptedAi) -> str:
    """The words of the last tutor request that name the objective that it teaches."""
    return tutor_requests(ai)[-1].messages[0]["content"][-1]["text"].split(" of this material")[0]


async def test_after_the_quiz_the_next_objective_opens_and_the_whole_conversation_stays(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_known(client, ai)
    before = await view(client, material_id)
    ai.scripts["tutor"] = [said("Now the second objective.")]

    opened = await start_ended(client, material_id)

    shown = await view(client, material_id)
    # The reply brings the whole view, so the screen asks for nothing more.
    assert opened[-1] == {"type": "replied", "teaching": shown}
    assert (shown["state"], shown["quiz"], shown["next"]) == ("teaching", None, None)
    assert shown["turns"] == [
        *before["turns"],
        {"role": "tutor", "text": "Now the second objective."},
    ]
    assert taught_objective(ai) == 'You teach the objective "Objective O2"'
    # O2 is on page 3, and it builds on C1 of page 1.
    assert ai.page_count(tutor_requests(ai)[-1]) == 2


async def test_the_view_names_the_next_objective_only_once_the_quiz_is_over(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai)
    during = (await know(client, material_id, "O1")).json()

    after = await take_quiz(client, material_id)

    assert (during["next"], during["every_objective_done"]) == (None, False)
    assert after["next"] == {
        "id": id_of(await material(client, material_id), "O2"),
        "title": "Objective O2",
        "builds_on_open": [],
        "can_quiz": True,
    }
    assert after["every_objective_done"] is False


async def test_a_gap_does_not_hold_the_next_objective_and_the_choice_names_the_gap_it_builds_on(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    # C1 gets the probe. O2 builds on it, and O3 does not.
    material_id = await quizzed_known(client, ai, "probe")

    second = (await view(client, material_id))["next"]
    opened = await know(client, material_id, "O2")
    third = (await take_quiz(client, material_id))["next"]

    assert (second["title"], second["builds_on_open"]) == ("Objective O2", ["Concept C1"])
    assert opened.status_code == 200
    assert (third["title"], third["builds_on_open"]) == ("Objective O3", [])


async def test_the_next_objective_follows_the_order_of_the_learner_and_leaves_out_a_removed_one(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [said()]
    material_id = await in_review(client, ai)
    await order(client, material_id, "O3", "O2", "O1")
    await remove(client, material_id, "O2")
    await know(client, material_id, "O3")

    shown = await take_quiz(client, material_id)
    await start_ended(client, material_id)

    assert shown["next"]["title"] == "Objective O1"
    assert taught_objective(ai) == 'You teach the objective "Objective O1"'


async def test_after_the_quiz_of_a_later_known_objective_the_first_one_with_no_quiz_is_next(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_known(client, ai, title="O2")

    after_second = (await view(client, material_id))["next"]["title"]
    await know(client, material_id, "O1")
    after_first = (await take_quiz(client, material_id))["next"]["title"]

    assert (after_second, after_first) == ("Objective O1", "Objective O3")


async def test_after_the_last_quiz_no_objective_is_next_and_the_view_says_that_all_are_done(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_known(client, ai)
    for title in ("O2", "O3"):
        await know(client, material_id, title)
        await take_quiz(client, material_id)
    asked = len(ai.requests)

    shown = await view(client, material_id)
    refused = await client.post(START.format(material_id))

    assert (shown["next"], shown["every_objective_done"]) == (None, True)
    assert (refused.status_code, refused.json()["detail"]) == (409, teaching.NO_NEXT)
    assert len(ai.requests) == asked


async def test_the_next_objective_does_not_open_during_a_teaching_or_a_quiz(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    in_teaching = await started(client, ai)
    ai.scripts.clear()
    quizzing = await in_quiz(client, ai)

    refused = [await client.post(START.format(m)) for m in (in_teaching, quizzing)]
    known = [await know(client, m, "O2") for m in (in_teaching, quizzing)]

    assert [r.status_code for r in (*refused, *known)] == [409] * 4
    assert {r.json()["detail"] for r in refused} == {teaching.STARTED}


async def test_after_a_quiz_only_the_next_objective_can_be_known(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_known(client, ai)

    refused = [await know(client, material_id, title) for title in ("O1", "O3")]
    known = await know(client, material_id, "O2")

    assert [r.status_code for r in refused] == [409, 409]
    assert (known.status_code, known.json()["state"]) == (200, "quiz")
    assert known.json()["turns"][-1] == {"role": "tutor", "text": "Question 1 on C3?"}


async def test_a_failed_start_of_the_next_objective_keeps_the_results_and_its_upload(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_known(client, ai)
    before = await view(client, material_id)
    ai.scripts["tutor"] = [ai_reply("", stop_reason=BROKEN_OFF), said()]

    failed = await start_ended(client, material_id)
    after = await view(client, material_id)
    uploads = len(ai.uploads)
    again = await start_ended(client, material_id)

    assert (failed[-1]["type"], again[-1]["type"]) == ("failed", "replied")
    assert after == before | {"failure": failed[-1]["detail"]}
    assert len(ai.uploads) == uploads


async def test_two_starts_of_the_next_objective_at_once_make_one_tutor_call(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi("tutor")
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await quizzed_known(client, held)
        clicks = [asyncio.create_task(client.post(START.format(material_id))) for _ in range(2)]
        async with asyncio.timeout(5):
            await held.asked.wait()
            [refused], _ = await asyncio.wait(clicks, return_when=asyncio.FIRST_COMPLETED)
        held.release.set()
        replies = await asyncio.gather(*clicks)

    assert refused.result().status_code == 409
    assert sorted(r.status_code for r in replies) == [200, 409]
    assert held.jobs().count("tutor") == 1
    assert len(await rows(empty_database, TutorConversation)) == 2


async def test_an_objective_with_no_quiz_question_does_not_hold_the_next_one(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    bare = [concept("C1") | {"questions": []}, concept("C2") | {"questions": []}]
    split = split_json([objective("O1", bare), objective("O2", [concept("C3"), concept("C4")])])
    material_id = await in_review(client, ai, split)
    ai.scripts |= {"tutor": [said()], "tutor_move": [said()]}
    ai.scripts["tutor_rating"] = rated("strong")
    await start_ended(client, material_id)
    await send(client, material_id, "Strong.")
    during = await view(client, material_id)
    await send(client, material_id, "Strong.")

    ended = await view(client, material_id)
    opened = events(await client.post(START.format(material_id)))

    assert during["next"] is None
    assert (ended["state"], ended["next"]["title"]) == ("ended", "Objective O2")
    assert opened[-1]["teaching"]["state"] == "teaching"


@pytest.mark.parametrize("title", ["O1", "O3"])
async def test_the_panel_keeps_the_state_of_each_quizzed_concept_during_a_later_objective(
    client: httpx.AsyncClient, ai: ScriptedAi, title: str
) -> None:
    material_id = await quizzed_known(client, ai, "probe", title=title)

    await start_ended(client, material_id)

    shown = await view(client, material_id)
    panel = {o["title"]: [c["state"] for c in o["concepts"]] for o in shown["objectives"]}
    assert panel[f"Objective {title}"] == ["not_yet", "explained"]


async def test_a_later_objective_starts_with_the_latest_messages_for_the_learners_language(
    client: httpx.AsyncClient, ai: ScriptedAi, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tutor, "SAMPLE_MESSAGES", 4)
    material_id = await in_review(client, ai)
    explained = "Ang selula ay gumagawa ng enerhiya." + "a" * 400
    ai.scripts["tutor"] = [said(explained, asks=False, new_try=("A?", "Yes.", "It.")), said()]
    ai.scripts["judge"] = [judged("probe")]
    await know(client, material_id, "O1")
    for text in ("Una.", 'Gumagawa ng "enerhiya".', "Mula sa pagkain." + "o" * 400):
        await answer(client, material_id, text)
        await settled(client, material_id)
    await work(client, material_id, "Concept C1")
    await explain(client, material_id, "Ano ito?")
    await later(client, material_id)
    # Suro shows its question again. That is no message of the learner.
    await work(client, material_id, "Concept C1")
    await answer_try(client, material_id, "12 J")
    await settled(client, material_id)
    await later(client, material_id)

    await start_ended(client, material_id)

    ending = tutor_requests(ai)[-1].messages[0]["content"][-1]["text"]
    cut = ("Mula sa pagkain." + "o" * 400)[: tutor.SAMPLE_LENGTH]
    assert ending.endswith(
        sample(
            ("quiz_answer", 'Gumagawa ng "enerhiya".'),
            ("quiz_answer", cut),
            ("learner_message", "Ano ito?"),
            # The tutor writes the question of a new try, so its answer is no quiz answer.
            ("learner_message", "12 J"),
            ("tutor_message", explained[: tutor.SAMPLE_LENGTH]),
        )
    )


async def test_quiz_answers_of_one_term_do_not_hide_the_learners_earlier_messages(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor_move"] = [said("Tama. Ano ang ATP?"), said("Tama ulit.", asks=False)]
    material_id = await ready(client, ai)
    await send(client, material_id, "Gumagawa ito ng enerhiya.")
    await send(client, material_id, "Opo, sa selula.")
    await client.post(OFFER.format(material_id), json={"accept": True})
    await take_quiz(client, material_id, "ATP")

    await start_ended(client, material_id)

    ending = tutor_requests(ai)[-1].messages[0]["content"][-1]["text"]
    assert ending.endswith(
        sample(
            ("learner_message", "Gumagawa ito ng enerhiya."),
            ("learner_message", "Opo, sa selula."),
            *[("quiz_answer", "ATP")] * len(QUESTIONS),
            ("tutor_message", "Tama ulit."),
        )
    )


async def test_a_message_that_the_learner_repeats_in_the_quiz_is_still_a_message(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    ai.scripts["tutor_move"] = [said("Tama. Ano pa?"), said("Tama ulit.", asks=False)]
    material_id = await ready(client, ai)
    await send(client, material_id, "Gumagawa ito ng enerhiya.")
    await send(client, material_id, "Cells make energy from food.")
    await client.post(OFFER.format(material_id), json={"accept": True})
    clock.time += timedelta(minutes=1)
    await take_quiz(client, material_id, "Cells make energy from food.")

    await start_ended(client, material_id)

    ending = tutor_requests(ai)[-1].messages[0]["content"][-1]["text"]
    assert ending.endswith(
        sample(
            ("learner_message", "Gumagawa ito ng enerhiya."),
            ("learner_message", "Cells make energy from food."),
            *[("quiz_answer", "Cells make energy from food.")] * len(QUESTIONS),
            ("tutor_message", "Tama ulit."),
        )
    )


async def test_the_latest_messages_are_by_time_and_from_this_material_only(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    await quizzed_known(client, ai)
    material_id = await quizzed_known(client, ai, "probe")
    clock.time += timedelta(minutes=1)
    await know(client, material_id, "O2")
    await take_quiz(client, material_id, "The second quiz.")
    clock.time += timedelta(minutes=1)
    # The work on an idea of the first objective goes on in the older conversation.
    ai.scripts["tutor"] = [said("Ganito.", asks=False, new_try=("A?", "Yes.", "It.")), said()]
    await work(client, material_id, "Concept C1")
    await explain(client, material_id, "Paano ito?")
    await later(client, material_id)

    await start_ended(client, material_id)

    ending = tutor_requests(ai)[-1].messages[0]["content"][-1]["text"]
    assert ending.endswith(
        sample(
            *[("quiz_answer", "My answer.")] * 3,
            *[("quiz_answer", "The second quiz.")] * 4,
            ("learner_message", "Paano ito?"),
            ("tutor_message", "Ganito.\n\nA?"),
        )
    )


async def test_a_skipped_objective_keeps_the_learners_latest_messages_for_its_open_ideas(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await in_review(client, ai)
    await know(client, material_id, "O1")
    for text in ("One.", "Two.", "Three."):
        await answer(client, material_id, text)
        await settled(client, material_id)
    ai.scripts["tutor"] = [said(asks=False, new_try=("A?", "Yes.", "It."))]
    ai.scripts["judge"] = [judged("probe")]
    await know(client, material_id, "O2")
    await take_quiz(client, material_id)
    await work(client, material_id, "Concept C3")

    await explain(client, material_id, None)

    ending = tutor_requests(ai)[-1].messages[0]["content"][-1]["text"]
    assert ending.endswith(sample(*(("quiz_answer", text) for text in ("One.", "Two.", "Three."))))


@pytest.mark.parametrize(
    ("first", "second"), [("Concept C3", "Concept C1"), ("Concept C1", "Concept C3")]
)
async def test_work_on_an_open_idea_gets_the_messages_from_another_objective(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock, first: str, second: str
) -> None:
    material_id = await quizzed_known(client, ai, "probe")
    ai.scripts["judge"] = [judged("probe"), judged()]
    await know(client, material_id, "O2")
    await take_quiz(client, material_id, "ATP")
    ai.scripts["tutor"] = [said("Ganito.", asks=False, new_try=("A?", "Yes.", "It."))]
    clock.time += timedelta(minutes=1)
    await work(client, material_id, first)
    await explain(client, material_id, "Hindi ko maintindihan.")
    await later(client, material_id)
    await work(client, material_id, second)

    await explain(client, material_id, None)

    assert note_of(tutor_requests(ai)[-1]).endswith(
        sample(
            *[("quiz_answer", "My answer.")] * 3,
            *[("quiz_answer", "ATP")] * 4,
            ("learner_message", "Hindi ko maintindihan."),
            ("tutor_message", "Ganito.\n\nA?"),
        )
    )


async def test_the_note_says_that_what_is_unclear_is_newer_than_the_messages_below_it(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_known(client, ai, "probe")
    await know(client, material_id, "O2")
    await take_quiz(client, material_id)
    ai.scripts["tutor"] = [said(asks=False, new_try=("A?", "Yes.", "It."))]
    await work(client, material_id, "Concept C1")

    await explain(client, material_id, "Hindi ko maintindihan.")

    assert note_of(tutor_requests(ai)[-1]).endswith(
        " The learner's message above is newer than the texts below."
        + sample(*[("quiz_answer", "My answer.")] * 7)
    )


async def test_work_on_an_open_idea_gets_no_messages_when_no_other_objective_started(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_known(client, ai, "probe")
    ai.scripts["tutor"] = [said(asks=False, new_try=("A?", "Yes.", "It."))]
    await work(client, material_id, "Concept C1")

    await explain(client, material_id, None)

    assert "My answer." not in note_of(tutor_requests(ai)[-1])


async def test_the_first_objective_has_no_sample_of_the_learners_language(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [said()]
    material_id = await in_review(client, ai)

    await start_ended(client, material_id)

    [request] = tutor_requests(ai)
    ending = request.messages[0]["content"][-1]["text"]
    assert ending.endswith(tutor.START_NOW.format(first='"Concept C1"'))


async def test_a_start_during_work_on_an_open_idea_says_what_to_finish(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed_known(client, ai, "probe")
    await work(client, material_id, "Concept C1")

    refused = await client.post(START.format(material_id))

    assert (refused.status_code, refused.json()["detail"]) == (409, teaching.IN_A_TRY)


async def test_a_reply_whose_view_fails_is_saved_and_the_stream_breaks_off(
    client: httpx.AsyncClient, ai: ScriptedAi, monkeypatch: pytest.MonkeyPatch
) -> None:
    ai.scripts["tutor"] = [said("Saved.")]
    material_id = await in_review(client, ai)
    with monkeypatch.context() as patched, pytest.raises(DBAPIError):
        patched.setattr(teaching, "teaching_view", refuse)
        await start_ended(client, material_id)

    shown = await view(client, material_id)

    assert (shown["state"], shown["writing"], shown["failure"]) == ("teaching", False, None)
    assert shown["turns"] == [{"role": "tutor", "text": "Saved."}]
