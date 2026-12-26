import asyncio
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from suro.database import Database
from suro.gap import gap, gap_rules
from suro.judge.judge import PLAIN_HINT
from suro.judge.judging import STUCK_AFTER
from suro.models import Concept, MasteryRecord, Page, QuizAnswer
from suro.outside import BROKEN_OFF, OutsideServices
from suro.outside.storage import LocalStorage
from tests.gap_support import (
    C1_HINT,
    C2_HINT,
    WITH_GAPS,
    answer_try,
    at_try_question,
    concept_ids,
    explain,
    later,
    quizzed,
    tried,
    work,
)
from tests.quiz_support import (
    READ_AGAIN,
    REFUSED,
    answer,
    in_quiz,
    judge_tasks,
    judged,
    saved_answers,
    settled,
    until,
    view,
)
from tests.support import FixedClock, HeldAi, ScriptedAi, ai_reply, open_client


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


async def test_a_hint_with_the_plural_of_an_own_word_of_the_concepts_name_is_shown(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    hint = "Your answer does not say what the Gaps of the junction let through."
    material_id = await quizzed(client, ai, [judged("probe", "R.", hint=hint)] * 7)
    async with empty_database.transaction() as db:
        await db.execute(
            update(Concept).where(Concept.name == "Concept C1").values(name="Gap junctions")
        )

    shown = await view(client, material_id)

    assert shown["quiz"]["results"][0]["reason"] == hint


@pytest.mark.parametrize(
    ("page", "hint", "shown_text"),
    [
        (
            "A gap junction joins two cells.",
            "Your answer leaves out what passes through the gap.",
            "Your answer leaves out what passes through the gap.",
        ),
        (
            "A gap junction joins two cells.",
            "Your answer does not show mastery of the gap.",
            PLAIN_HINT,
        ),
        (
            "A Master's degree takes two years.",
            "Your answer does not show mastery of the master's degree.",
            PLAIN_HINT,
        ),
    ],
)
async def test_only_the_own_words_of_the_concepts_passage_are_shown(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    page: str,
    hint: str,
    shown_text: str,
) -> None:
    material_id = await quizzed(client, ai, [judged("probe", "R.", hint=hint)] * 7)
    # The passage of the concept C1 is its page 2.
    async with empty_database.transaction() as db:
        await db.execute(update(Page).where(Page.number == 2).values(text=page))

    shown = await view(client, material_id)

    assert shown["quiz"]["results"][0]["reason"] == shown_text


async def test_an_old_answer_shows_its_reason_with_the_own_words_of_the_passage(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    reason = "Your answer named the gap. It did not say what passes through it."
    material_id = await quizzed(client, ai, [judged("probe", reason)] * 7)
    async with empty_database.transaction() as db:
        await db.execute(update(QuizAnswer).values(hint=None))
        await db.execute(
            update(Page).where(Page.number == 2).values(text="A gap junction joins two cells.")
        )

    shown = await view(client, material_id)

    assert shown["quiz"]["results"][0]["reason"] == reason


async def test_a_word_that_only_starts_like_gap_is_shown(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    material_id = await quizzed(client, ai, [judged("probe", "R.", hint="A gaping hole.")] * 7)

    shown = await view(client, material_id)

    assert shown["quiz"]["results"][0]["reason"] == "A gaping hole."


async def test_while_suro_reads_an_answer_of_a_new_try_the_results_stay_and_the_learner_can_leave(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi()
    held.release.set()
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await at_try_question(client, held)
        held.scripts["judge"] = [judged("probe", "Not yet.", hint="Name the fuel.")]
        held.release.clear()
        held.asked.clear()
        await answer_try(client, material_id, "Less.")
        async with asyncio.timeout(5):
            await held.asked.wait()
        during = await view(client, material_id)
        left = await later(client, material_id)
        held.release.set()
        after = await settled(client, material_id)

    assert (during["quiz"]["reading"], during["gap"]["answered"]) == (True, True)
    assert [c["state"] for c in during["quiz"]["results"]][:2] == ["not_yet", "not_yet"]
    assert during["quiz"]["results"][0]["unchecked_answers"] == 0
    assert left.status_code == 200
    assert (left.json()["state"], left.json()["gap"]) == ("results", None)
    # The verdict lands after the leave: it counts the try, and keeps the learner on the results.
    assert (after["state"], after["gap"]) == ("results", None)
    assert after["quiz"]["results"][0]["tries"] == 2


async def test_a_learner_back_during_a_lost_judge_call_sees_when_to_read_again_and_can_then(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    material_id = await at_try_question(client, ai)
    # A server that stops during the call cancels it, and nothing saves a failure.
    ai.scripts["judge"] = [asyncio.CancelledError()]
    await answer_try(client, material_id, "Less.")
    await until(lambda: not judge_tasks())
    await later(client, material_id)

    back = await view(client, material_id)
    clock.time += STUCK_AFTER
    lost = await view(client, material_id)

    # The answer started its judge call at the clock's start, 2026-01-01 at midnight UTC.
    assert (back["quiz"]["reading"], back["quiz"]["read_again_at"]) == (
        True,
        "2026-01-01T00:25:00Z",
    )
    assert (back["quiz"]["unread"], back["quiz"]["results"][0]["can_work"]) == (0, False)
    assert (lost["quiz"]["reading"], lost["quiz"]["read_again_at"]) == (False, None)
    assert lost["quiz"]["unread"] == 1


async def test_a_verdict_that_commits_while_the_view_reads_does_not_mix_into_it(
    empty_database: Database,
    clock: FixedClock,
    storage: LocalStorage,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    held = HeldAi()
    held.release.set()
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await at_try_question(client, held)
        held.scripts["judge"] = [judged("probe", "Not yet.", hint="Name the fuel.")]
        held.release.clear()
        held.asked.clear()
        await answer_try(client, material_id, "It stops.")
        async with asyncio.timeout(5):
            await held.asked.wait()
        real = gap_rules.answers_of

        async def after_the_verdict(db: AsyncSession, conversation_id: int) -> list[QuizAnswer]:
            # The view has read the conversation. The judge commits its probe on try 2 now.
            monkeypatch.setattr(gap_rules, "answers_of", real)
            held.release.set()
            async with asyncio.timeout(5):
                await asyncio.wait(judge_tasks())
            return await real(db, conversation_id)

        monkeypatch.setattr(gap_rules, "answers_of", after_the_verdict)
        during = await view(client, material_id)
        after = await settled(client, material_id)

    shown = (during["state"], during["gap"]["answered"], during["quiz"]["reading"])
    assert shown == ("gap_question", True, True)
    assert during["gap"]["try_number"] == 2
    assert (after["state"], after["gap"]["try_number"]) == ("gap_unclear", 3)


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
    assert shown["quiz"]["suggestion"] == {"concept_id": c2["id"], "because": "not_checked"}


async def test_a_quiz_answer_that_suro_reads_again_during_a_try_hides_every_verdict_of_the_quiz(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    held = HeldAi("judge")
    held.release.set()
    outside = OutsideServices(ai=held, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        # C1 is a gap, the first answer on C2 broke, and every other answer gets a move on.
        broken = ConnectionError("The network is down.")
        held.scripts["judge"] = [judged("probe", "Vague.", hint="H."), broken, judged()]
        material_id = await in_quiz(client, held)
        for n in range(7):
            await answer(client, material_id, f"My answer {n}.")
            await settled(client, material_id)
        await work(client, material_id, "Concept C1")
        held.scripts["tutor"] = [tried()]
        await explain(client, material_id, None)
        held.release.clear()

        await client.post(READ_AGAIN.format(material_id))
        during = await view(client, material_id)
        held.release.set()

    assert during["state"] == "gap_question"
    assert {c["state"] for c in during["objectives"][0]["concepts"]} == {"not_asked"}


async def test_the_time_to_read_a_try_again_is_its_own_and_not_that_of_another_answer(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock
) -> None:
    # The first question of C2 stays unread, and the try is on C1.
    verdicts = [judged("probe"), ai_reply("", stop_reason=BROKEN_OFF), *[judged()] * 5]
    material_id = await quizzed(client, ai, verdicts)
    await work(client, material_id, "Concept C1")
    ai.scripts["tutor"] = [tried()]
    await explain(client, material_id, None)
    # A server that stops during a judge call cancels it, and nothing saves a failure.
    ai.scripts["judge"] = [asyncio.CancelledError(), asyncio.CancelledError()]
    await answer_try(client, material_id, "Less.")
    await until(lambda: not judge_tasks())
    clock.time += timedelta(minutes=20)

    assert (await client.post(READ_AGAIN.format(material_id))).status_code == 200
    await until(lambda: not judge_tasks())

    shown = await view(client, material_id)
    assert shown["gap"]["read_again_at"] == "2026-01-01T00:25:00Z"
    assert shown["quiz"]["read_again_at"] == "2026-01-01T00:45:00Z"
