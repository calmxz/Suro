"""The script of a paid run: its server, its list of sessions, and its answers from a file."""

import asyncio
import json
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import timedelta
from pathlib import Path

import httpx
import pytest
import uvicorn
from sqlalchemy import update

from suro.assessment.assessment_models import AssessmentQuestion
from suro.database import Database
from suro.models import Page, QuizQuestion
from suro.outside import AiRequest, OutsideServices
from suro.outside.storage import LocalStorage
from suro.settings import LOCAL_DATABASE_URL, database_url
from tests import paid_run
from tests.assessment_support import ASSESSMENT_ANSWERS, assessed, quizzed_all, start, write_asked
from tests.gap_support import work
from tests.objective_support import know, quizzed_known, take_quiz
from tests.quiz_support import QUIZ_ANSWERS, QUIZ_START, judge_message, judged, view
from tests.refusal_support import again, concept_of, quizzed_but_c1
from tests.review_support import id_of, in_review, material
from tests.support import (
    FixedClock,
    HeldAi,
    Scripted,
    ScriptedAi,
    ai_reply,
    concept,
    give_text,
    ledger_lines,
    objective,
    open_client,
    split_json,
)
from tests.teaching_support import rows, said, send, started


async def run(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, *arguments: str
) -> list[str]:
    """Runs the script with these arguments against the app. It gives the path of each write."""
    loop = asyncio.get_running_loop()
    writes: list[str] = []

    def to_the_app(request: httpx.Request) -> httpx.Response:
        if request.method != "GET":
            writes.append(request.url.path)
        body = json.loads(request.content) if request.content else None
        sent = client.request(request.method, request.url.path, json=body)
        reply = asyncio.run_coroutine_threadsafe(sent, loop).result(10)
        return httpx.Response(reply.status_code, content=reply.content)

    to_app = httpx.Client(transport=httpx.MockTransport(to_the_app))
    with monkeypatch.context() as patch:
        patch.setattr(httpx, "Client", lambda **_: to_app)
        patch.setattr("sys.argv", ["paid_run", *arguments])
        # A script that never ends fails the test. The thread ends when the test releases the judge.
        async with asyncio.timeout(60):
            await asyncio.to_thread(paid_run.main)
    return writes


async def listed(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> dict[int, str]:
    """What the action "sessions" prints, by the ID of the session. A request that writes fails."""
    assert await run(client, monkeypatch, "sessions") == []
    blocks = capsys.readouterr().out.strip().split("\n\n")
    return {int(block.split()[0]): block for block in blocks}


def test_the_server_of_a_paid_run_uses_the_copy(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SURO_DATABASE_URL", LOCAL_DATABASE_URL)
    reached: list[str] = []
    monkeypatch.setattr(uvicorn, "run", lambda *_, **__: reached.append(database_url()))
    monkeypatch.setattr("sys.argv", ["paid_run", "server"])

    paid_run.main()

    assert [url.rsplit("/", 1)[1] for url in reached] == ["suro_dev"]


async def test_the_list_names_the_objective_that_opens_next_and_makes_no_call(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    empty_database: Database,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ai.replies = [ai_reply(split_json(session_name="Cells and food"))]
    archived = await give_text(client)
    await client.post(f"/api/materials/{archived}/archived", json={"archived": True})
    between = await quizzed_known(client, ai)
    following = id_of(await material(client, between), "O2")
    lines = len(await ledger_lines(empty_database))
    async with empty_database.transaction() as db:
        page = Page.material_id == between, Page.number == 2
        await db.execute(update(Page).where(*page).values(unreadable_reason="picture"))

    shown = await listed(client, monkeypatch, capsys)

    assert list(shown) == [between, archived]
    assert "state: results | writing: False" in shown[between]
    assert "readable pages: True | unreadable: [2]" in shown[between]
    assert f"next: {following} 'Objective O2' | straight to its quiz: True" in shown[between]
    assert shown[archived].startswith(f"{archived} 'Cells and food'\n")
    assert "material: ready | archived: True" in shown[archived]
    assert len(await ledger_lines(empty_database)) == lines


async def test_the_list_says_why_it_names_no_next_objective(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ai.replies = [RuntimeError("It broke.")]
    failed = await give_text(client)
    teaching = await started(client, ai)
    in_quiz = await in_review(client, ai)
    await know(client, in_quiz, "O1")
    on_gap = await quizzed_known(client, ai, "probe")
    assert (await work(client, on_gap, "Concept C1")).status_code == 200
    done = await quizzed_known(client, ai)
    for title in ("O2", "O3"):
        await know(client, done, title)
        await take_quiz(client, done)
    trying = await quizzed_but_c1(client, ai)
    await again(client, trying, "C1")
    # The quiz on C1 of O1 is open, and the quiz of the current objective, O2, is over.
    in_its_quiz = await quizzed_but_c1(client, ai)
    await know(client, in_its_quiz, "O2")
    await take_quiz(client, in_its_quiz)
    ai.scripts["tutor"] = [said("Here is C1.")]
    await again(client, in_its_quiz, "C1")
    await send(client, in_its_quiz, "Strong.")
    assert (await client.post(QUIZ_START.format(in_its_quiz))).json()["state"] == "quiz"
    not_started = await in_review(client, ai)

    shown = await listed(client, monkeypatch, capsys)

    reasons = {number: block.splitlines()[-1].strip() for number, block in shown.items()}
    assert reasons == {
        failed: "next: none, because the material is not ready",
        teaching: "next: none, because the teaching or a quiz is not over",
        in_quiz: "next: none, because the teaching or a quiz is not over",
        on_gap: "next: none, because the learner works on a gap",
        done: "next: none, because every objective is done",
        trying: "next: none, because the learner tries a concept again",
        in_its_quiz: "next: none, because the teaching or a quiz is not over",
        not_started: "next: not named, because the teaching has not started: see the action material",
    }


async def test_a_control_character_in_a_title_does_not_reach_the_console(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    first = objective("O1", [concept("C1")])
    second = objective("O2", [concept("C2")]) | {"title": "Año\x9b2J\u202e"}
    between = await in_review(client, ai, split_json([first, second]))
    ai.scripts["judge"] = [judged()]
    await know(client, between, "O1")
    await take_quiz(client, between)

    shown = await listed(client, monkeypatch, capsys)

    assert "'Año\\x9b2J\\u202e'" in shown[between]


@pytest.fixture
async def polled(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> AsyncIterator[asyncio.Event]:
    """Set when the script waits for the judge. The waits are short, and the log is not a real one.

    It is set at the end too, so that a judge that waits for it does not outlive the test.
    """
    loop, event, sleep = asyncio.get_running_loop(), asyncio.Event(), time.sleep

    def wait(_: float) -> None:
        loop.call_soon_threadsafe(event.set)
        sleep(0.01)

    monkeypatch.setattr(paid_run.time, "sleep", wait)
    monkeypatch.setattr(paid_run, "LOG", tmp_path / "log" / "requests.jsonl")
    yield event
    event.set()


@pytest.fixture
def answers_file(tmp_path: Path, empty_database: Database) -> Callable[..., Awaitable[str]]:
    """Writes the file with an answer to each question that Suro wrote, but not to these ones."""

    async def write(
        *without: str,
        text: str = "My answer.",
        encoding: str = "utf-8",
        of: type[AssessmentQuestion | QuizQuestion] = AssessmentQuestion,
    ) -> str:
        questions = await rows(empty_database, of)
        answers = {q.id: text for q in questions if q.question not in without}
        file = tmp_path / "answers.json"
        file.write_text(json.dumps(answers), encoding=encoding)
        return str(file)

    return write


async def test_it_waits_for_the_one_more_question_and_a_second_run_answers_it_and_starts_no_other_one(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    clock: FixedClock,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    answers_file: Callable[..., Awaitable[str]],
    polled: asyncio.Event,
) -> None:
    material_id = await quizzed_all(client, ai)
    # The time puts the question after the turns of the other objective.
    clock.time += timedelta(minutes=1)
    await start(client, material_id)
    # The last answer gets the probe, and only once the script waits for it. The calls of the judge
    # run at once, so the question decides the verdict, and not the order.
    next_reply = ai.next_reply

    async def probe_the_last(request: AiRequest) -> Scripted:
        reply = await next_reply(request)
        if request.job == "judge" and "New why question 1 on C2?" in judge_message(request):
            await polled.wait()
            return judged("probe")
        return reply

    monkeypatch.setattr(ai, "next_reply", probe_the_last)
    action = ("assess-answers", str(material_id))

    writes = await run(client, monkeypatch, *action, await answers_file())
    # No file can hold the answer yet, because Suro wrote the question during the run.
    printed = capsys.readouterr().out
    assert "NO ANSWER" in printed
    assert "New why question 2 on C2?" in printed
    writes += await run(client, monkeypatch, *action, await answers_file())

    shown = await view(client, material_id)
    assert [t["text"] for t in shown["turns"] if t["text"].startswith("New ")] == [
        "New use question 1 on C1?",
        "New use question 1 on C2?",
        "New why question 1 on C2?",
        "New why question 2 on C2?",
    ]
    assert writes == [ASSESSMENT_ANSWERS.format(material_id)] * 4
    after = shown["assessment"]
    assert (after["running"], after["objective"]) == (False, "Objective O2")


async def test_it_stops_and_prints_a_question_with_no_answer_in_the_file_and_then_goes_on(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    clock: FixedClock,
    empty_database: Database,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    answers_file: Callable[..., Awaitable[str]],
    polled: asyncio.Event,
) -> None:
    material_id = await quizzed_all(client, ai)
    # The time puts the question after the turns of the other objective.
    clock.time += timedelta(minutes=1)
    await start(client, material_id)
    missing = "New why question 1 on C2?"
    questions = await rows(empty_database, AssessmentQuestion)
    [id_] = [q.id for q in questions if q.question == missing]
    action = ("assess-answers", str(material_id))

    before = await run(client, monkeypatch, *action, await answers_file(missing))
    printed = capsys.readouterr().out
    after = await run(client, monkeypatch, *action, await answers_file())

    assert len(before) == 2
    assert "NO ANSWER" in printed
    assert f'"id": {id_}' in printed
    assert missing in printed
    assert len(after) == 1
    assert (await view(client, material_id))["assessment"]["running"] is False


async def test_it_prints_a_refusal_and_stops(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    answers_file: Callable[..., Awaitable[str]],
    polled: asyncio.Event,
) -> None:
    material_id = await quizzed_all(client, ai)
    await start(client, material_id)
    # The server refuses an answer with no text.
    file = await answers_file(text=" ")

    writes = await run(client, monkeypatch, "assess-answers", str(material_id), file)

    assert len(writes) == 1
    assert "REFUSED 400" in capsys.readouterr().out


async def test_it_stops_after_the_time_limit_when_the_judge_does_not_answer(
    empty_database: Database,
    clock: FixedClock,
    storage: LocalStorage,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    answers_file: Callable[..., Awaitable[str]],
    polled: asyncio.Event,
) -> None:
    ai = HeldAi("nothing")
    monkeypatch.setattr(paid_run, "READING_LIMIT", 0.1)
    async with open_client(empty_database, OutsideServices(ai, clock, storage)) as client:
        material_id = await quizzed_all(client, ai)
        await start(client, material_id)
        ai.job = "judge"

        file = await answers_file()
        try:
            writes = await run(client, monkeypatch, "assess-answers", str(material_id), file)
        finally:
            ai.release.set()

    assert len(writes) == 3
    assert polled.is_set()
    printed = capsys.readouterr().out
    assert '"reading": true' in printed
    assert "STILL READING" in printed


async def test_the_action_of_the_quiz_answers_the_whole_quiz_and_waits_for_the_judge(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    answers_file: Callable[..., Awaitable[str]],
    polled: asyncio.Event,
) -> None:
    ai.scripts["judge"] = [judged()]
    material_id = await in_review(client, ai)
    await know(client, material_id, "O1")
    file = await answers_file(of=QuizQuestion)
    next_reply = ai.next_reply

    async def once_polled(request: AiRequest) -> Scripted:
        await polled.wait()
        return await next_reply(request)

    monkeypatch.setattr(ai, "next_reply", once_polled)

    writes = await run(client, monkeypatch, "answers", str(material_id), file)

    # O1 has a fact with 1 question, and an idea with 2.
    assert writes == [QUIZ_ANSWERS.format(material_id)] * 3
    printed = capsys.readouterr().out
    assert "state: results" in printed
    assert '"reading": false' in printed


@pytest.mark.parametrize("action", ["answers", "assess-answers"])
async def test_it_says_that_nothing_is_in_work_when_it_sends_no_answer(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    polled: asyncio.Event,
    action: str,
) -> None:
    before_quiz = action == "answers"
    material_id = await (in_review if before_quiz else quizzed_all)(client, ai)
    file = tmp_path / "answers.json"
    file.write_text('{"1": "My answer."}', encoding="utf-8")

    writes = await run(client, monkeypatch, action, str(material_id), str(file))

    assert writes == []
    assert "NOTHING SENT" in capsys.readouterr().out


async def test_it_says_that_a_broken_answer_needs_assess_again(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    answers_file: Callable[..., Awaitable[str]],
    polled: asyncio.Event,
) -> None:
    material_id = await quizzed_all(client, ai)
    await start(client, material_id)
    ai.scripts["judge"] = [ai_reply("not JSON"), judged()]

    await run(client, monkeypatch, "assess-answers", str(material_id), await answers_file())

    after = (await view(client, material_id))["assessment"]
    assert (after["running"], after["reading"], after["question"]) == (True, False, None)
    assert (after["unread"], after["needs_question"]) == (1, False)
    assert "run assess-again" in capsys.readouterr().out


async def test_it_says_that_a_missing_question_needs_assess(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    answers_file: Callable[..., Awaitable[str]],
    polled: asyncio.Event,
) -> None:
    material_id = await quizzed_all(client, ai)
    await start(client, material_id)
    # A cut-off reply brings a new question, and Suro cannot write it.
    ai.scripts["judge"] = [judged(stop_reason="max_tokens")]
    ai.scripts["question_writer"] = [ai_reply("not JSON")]

    await run(client, monkeypatch, "assess-answers", str(material_id), await answers_file())

    after = (await view(client, material_id))["assessment"]
    assert (after["running"], after["reading"], after["question"]) == (True, False, None)
    assert (after["unread"], after["needs_question"]) == (0, True)
    assert "run assess, " in capsys.readouterr().out


async def test_it_says_that_a_broken_answer_of_the_quiz_is_not_read(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    answers_file: Callable[..., Awaitable[str]],
    polled: asyncio.Event,
) -> None:
    ai.scripts["judge"] = [ai_reply("not JSON"), judged()]
    material_id = await in_review(client, ai)
    await know(client, material_id, "O1")
    file = await answers_file(of=QuizQuestion)

    await run(client, monkeypatch, "answers", str(material_id), file)

    assert (await view(client, material_id))["quiz"]["unread"] == 1
    assert "send POST quiz/read-again" in capsys.readouterr().out


async def test_it_reads_an_answers_file_with_a_byte_order_mark(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
    answers_file: Callable[..., Awaitable[str]],
    polled: asyncio.Event,
) -> None:
    material_id = await quizzed_all(client, ai)
    await start(client, material_id)
    file = await answers_file(encoding="utf-8-sig")

    writes = await run(client, monkeypatch, "assess-answers", str(material_id), file)

    assert len(writes) == 3


async def test_the_action_check_starts_a_new_check_of_the_concept(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    clock: FixedClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    material_id = await quizzed_all(client, ai)
    shown = await assessed(client, ai, clock, material_id)
    ai.scripts["question_writer"] = [write_asked]

    writes = await run(
        client, monkeypatch, "check", str(material_id), str(concept_of(shown, "C1")["id"])
    )

    assert writes == [f"/api/materials/{material_id}/assessment/check"]
    assert (await view(client, material_id))["assessment"]["check_on"] == "Concept C1"
