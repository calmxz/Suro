"""The script of a paid run: its server never reaches the main database, and its list only reads."""

import asyncio

import httpx
import pytest
import uvicorn

from suro.database import Database
from suro.settings import LOCAL_DATABASE_URL, database_url
from tests import paid_run
from tests.gap_support import work
from tests.objective_support import know, quizzed_known, take_quiz
from tests.quiz_support import QUIZ_START, judged
from tests.refusal_support import again, quizzed_but_c1
from tests.review_support import id_of, in_review, material
from tests.support import (
    ScriptedAi,
    ai_reply,
    concept,
    give_text,
    ledger_lines,
    objective,
    split_json,
)
from tests.teaching_support import said, send, started


async def listed(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> dict[int, str]:
    """What the action "sessions" prints, by the ID of the session. A request that writes fails."""
    loop = asyncio.get_running_loop()

    def to_the_app(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        reply = asyncio.run_coroutine_threadsafe(client.get(request.url.path), loop).result(10)
        return httpx.Response(reply.status_code, content=reply.content)

    to_app = httpx.Client(transport=httpx.MockTransport(to_the_app))
    monkeypatch.setattr(httpx, "Client", lambda **_: to_app)
    monkeypatch.setattr("sys.argv", ["paid_run", "sessions"])

    await asyncio.to_thread(paid_run.main)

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

    shown = await listed(client, monkeypatch, capsys)

    assert list(shown) == [between, archived]
    assert "state: results | writing: False" in shown[between]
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
