import asyncio
import json
from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager
from dataclasses import replace
from typing import Any

import httpx
import pytest
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.requests import ClientDisconnect

from suro.app import create_app
from suro.database import Database
from suro.models import Concept, Learner, TutorConversation
from suro.outside import (
    BROKEN_OFF,
    TOO_LONG,
    AiReply,
    AiRequest,
    Attempt,
    CancelledWithReply,
    OutsideServices,
)
from suro.outside.storage import LocalStorage
from suro.teaching import teaching_reply
from suro.tutor import tutor_reply
from tests.support import (
    FixedClock,
    ScriptedAi,
    Streamed,
    ai_reply,
    app_tasks_ended,
    ledger_lines,
    off_schema,
    open_client,
    refuse,
)
from tests.teaching_support import (
    MESSAGES,
    START,
    TEACHING,
    events,
    learner_words,
    rated,
    ready_material,
    said,
    saved_turns,
    send,
    started,
    tutor_json,
    tutor_requests,
)

FAILURES = {
    "refusal": (ai_reply("", stop_reason="refusal", refusal_category="bio"), "other words"),
    "broken off": (Streamed(['{"message": "Cel'], ai_reply("", stop_reason=BROKEN_OFF)), "again"),
    "max_tokens": (ai_reply(tutor_json()[:20], stop_reason="max_tokens"), "too long"),
    "off schema": (off_schema(tutor_json()), "again"),
    "invalid JSON": (ai_reply('{"message": "Cells"}'), "again"),
    "no words": (said(" "), "again"),
    "advisor pause": (ai_reply(tutor_json(), stop_reason="pause_turn"), "again"),
    "no reply": (ConnectionError("The network is down."), "again"),
    # A lone surrogate cannot go back to the API as UTF-8.
    "lone surrogate": (
        replace(
            said(),
            content=[
                {"type": "thinking", "thinking": "Plan \ud800.", "signature": "c2ln"},
                {"type": "text", "text": tutor_json()},
            ],
        ),
        "again",
    ),
}


@pytest.mark.parametrize(("reply", "words"), FAILURES.values(), ids=FAILURES.keys())
async def test_a_failed_reply_writes_a_ledger_line_for_each_call_and_adds_no_turn(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, reply: Any, words: str
) -> None:
    ai.scripts["tutor"] = [said("First.")]
    ai.scripts["tutor_rating"] = rated("weak")
    ai.scripts["tutor_move"] = [reply, said("Second.")]
    material_id = await started(client, ai)
    lines = len(await ledger_lines(empty_database))

    failed = await send(client, material_id, "Energy.")
    again = await send(client, material_id, "Energy, again.")

    assert failed[-1]["type"] == "failed"
    assert words in failed[-1]["detail"]
    assert "bio" not in failed[-1]["detail"]
    assert len(await ledger_lines(empty_database)) == lines + 4
    assert (await tutor_jobs(empty_database))[1:] == ["tutor_rating", "tutor_move"] * 2
    # The next request starts from the conversation before the failed reply.
    first, _, _, retried, _ = tutor_requests(ai)
    assert retried.messages[0] == first.messages[0]
    assert [m["role"] for m in retried.messages] == ["user", "assistant", "user"]
    assert learner_words(retried) == "Energy, again."
    assert len(await saved_turns(empty_database)) == 6
    assert again[-1]["type"] == "replied"


RATING_FAILURES = {
    name: FAILURES[name] for name in ("refusal", "broken off", "off schema", "no reply")
}


@pytest.mark.parametrize(("reply", "words"), RATING_FAILURES.values(), ids=RATING_FAILURES.keys())
async def test_a_failed_rating_call_makes_no_move_call_adds_no_turn_and_writes_its_ledger_line(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, reply: Any, words: str
) -> None:
    ai.scripts["tutor"] = [said("First.")]
    ai.scripts["tutor_rating"] = [reply]
    ai.scripts["tutor_move"] = [said("Second.")]
    material_id = await started(client, ai)
    lines = len(await ledger_lines(empty_database))

    failed = await send(client, material_id, "Energy.")

    assert failed[-1]["type"] == "failed"
    assert words in failed[-1]["detail"]
    assert "bio" not in failed[-1]["detail"]
    assert [r.job for r in tutor_requests(ai)] == ["tutor", "tutor_rating"]
    assert len(await saved_turns(empty_database)) == 2
    assert [line.job for line in (await ledger_lines(empty_database))[lines:]] == ["tutor_rating"]


async def tutor_jobs(database: Database) -> list[str]:
    """The jobs of the tutor's ledger lines, in order."""
    return [line.job for line in await ledger_lines(database) if line.job.startswith("tutor")]


FIRST_FAILURES = {
    "broken off": (
        ai_reply("", stop_reason=BROKEN_OFF),
        "Suro's reply broke off. Try again.",
    ),
    "off schema": (off_schema(tutor_json()), "Suro's reply broke off. Try again."),
    "too long": (
        ai_reply("", stop_reason=TOO_LONG),
        "The pages of this objective are more than Suro can read at once.",
    ),
}


@pytest.mark.parametrize(("reply", "detail"), FIRST_FAILURES.values(), ids=FIRST_FAILURES.keys())
async def test_a_failed_first_reply_says_why_writes_one_ledger_line_and_starts_nothing(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, reply: Any, detail: str
) -> None:
    ai.scripts["tutor"] = [reply, said()]
    material_id = await ready_material(client, ai)

    failed = events(await client.post(START.format(material_id)))
    shown = (await client.get(TEACHING.format(material_id))).json()
    again = events(await client.post(START.format(material_id)))

    assert failed[-1] == {"type": "failed", "detail": detail}
    assert (shown["state"], shown["turns"]) == ("not_started", [])
    assert again[-1]["type"] == "replied"
    assert len(await ledger_lines(empty_database, "tutor")) == 2


async def test_a_first_objective_with_no_readable_page_fails_before_any_upload_or_call(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    material_id = await ready_material(client, ai)
    async with empty_database.transaction() as db:
        await db.execute(update(Concept).values(pages=[]))
    uploads = len(ai.uploads)

    failed = events(await client.post(START.format(material_id)))

    assert failed == [
        {
            "type": "failed",
            "detail": "Suro found no page of this material that it can teach this objective from.",
        }
    ]
    assert len(ai.uploads) == uploads
    assert tutor_requests(ai) == []
    async with empty_database.transaction() as db:
        assert (await db.scalars(select(TutorConversation))).all() == []


async def test_the_screen_keeps_the_words_of_a_failed_reply_until_the_next_reply_starts(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    refusal = FAILURES["refusal"][0]
    ai.scripts["tutor"] = [said("First.")]
    ai.scripts["tutor_rating"] = rated("weak")
    ai.scripts["tutor_move"] = [refusal, said("Second.")]
    material_id = await started(client, ai)

    before = (await client.get(TEACHING.format(material_id))).json()
    failed = await send(client, material_id, "Energy.")
    after_failure = (await client.get(TEACHING.format(material_id))).json()
    await send(client, material_id, "Energy, again.")
    after_reply = (await client.get(TEACHING.format(material_id))).json()

    assert before["failure"] is None
    assert after_failure["failure"] == failed[-1]["detail"]
    assert after_reply["failure"] is None


async def test_a_reply_too_long_for_the_conversation_says_so_and_adds_nothing(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    too_long = ai_reply("", stop_reason="model_context_window_exceeded")
    ai.scripts["tutor"] = [said("First.")]
    ai.scripts["tutor_rating"] = rated("weak")
    ai.scripts["tutor_move"] = [too_long, said("Second.")]
    material_id = await started(client, ai)

    failed = await send(client, material_id, "Energy.")
    shown = (await client.get(TEACHING.format(material_id))).json()

    assert failed[-1] == {
        "type": "failed",
        "detail": "This conversation is too long for Suro to go on.",
    }
    assert await tutor_jobs(empty_database) == ["tutor", "tutor_rating", "tutor_move"]
    assert (shown["state"], shown["turns"]) == ("teaching", [{"role": "tutor", "text": "First."}])


async def test_a_cancelled_reply_writes_a_ledger_line_for_each_call_and_frees_the_step(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    broken = ai_reply(
        "", stop_reason=BROKEN_OFF, attempts=[Attempt("claude-sonnet-5-5", 9, 9, 0, 0)]
    )
    ai.scripts["tutor_rating"] = rated("weak")
    ai.scripts["tutor_move"] = [CancelledWithReply(broken), said("Again.")]
    material_id = await started(client, ai)
    lines = len(await ledger_lines(empty_database))

    cancelled = await send(client, material_id, "Energy.")
    again = await send(client, material_id, "Energy.")

    assert cancelled[-1]["type"] == "failed"
    written = (await ledger_lines(empty_database))[lines:]
    assert [(line.job, line.stop_reason) for line in written] == [
        ("tutor_rating", "end_turn"),
        ("tutor_move", BROKEN_OFF),
        ("tutor_rating", "end_turn"),
        ("tutor_move", "end_turn"),
    ]
    assert again[-1]["type"] == "replied"
    assert len(await saved_turns(empty_database)) == 6


@pytest.mark.usefixtures("fast_retries")
async def test_a_save_that_fails_once_keeps_the_reply_and_its_turns_once(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ai.scripts["tutor_rating"] = rated("weak")
    ai.scripts["tutor_move"] = [said("Kept.")]
    material_id = await started(client, ai)
    real = teaching_reply.record
    failures = [refuse]
    monkeypatch.setattr(
        teaching_reply, "record", lambda *args: (failures.pop() if failures else real)(*args)
    )

    replied = await send(client, material_id, "Energy.")

    assert replied[-1]["type"] == "replied"
    assert replied[-1]["teaching"]["state"] == "teaching"
    assert replied[-1]["teaching"]["turns"][-1]["text"] == "Kept."
    assert [turn.position for turn in await saved_turns(empty_database)] == [0, 1, 2, 3, 4, 5]
    assert await tutor_jobs(empty_database) == ["tutor", "tutor_rating", "tutor_move"]


@pytest.mark.usefixtures("fast_retries")
async def test_a_save_that_reported_a_failure_after_its_commit_counts_once(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ai.scripts["tutor_rating"] = rated("strong")
    ai.scripts["tutor_move"] = [said("Next.")]
    material_id = await started(client, ai)
    real_record, real_transaction = teaching_reply.record, empty_database.transaction
    recorded = []

    def record(*args: Any) -> None:
        recorded.append(args)
        real_record(*args)

    @asynccontextmanager
    async def transaction(*, snapshot: bool = False) -> AsyncGenerator[AsyncSession]:
        async with real_transaction(snapshot=snapshot) as db:
            yield db
        if len(recorded) == 1 and len(await saved_turns_now(real_transaction)) == 6:
            recorded.append("reported")
            raise OSError("The connection dropped after the commit.")

    monkeypatch.setattr(teaching_reply, "record", record)
    monkeypatch.setattr(empty_database, "transaction", transaction)
    replied = await send(client, material_id, "A strong answer.")
    monkeypatch.undo()

    assert replied[-1]["type"] == "replied"
    assert "reported" in recorded
    assert [turn.position for turn in await saved_turns(empty_database)] == [0, 1, 2, 3, 4, 5]
    async with empty_database.transaction() as db:
        conversation = (await db.scalars(select(TutorConversation))).one()
    assert (conversation.strong_in_row, conversation.concept_position) == (1, 1)


async def saved_turns_now(transaction: Callable[[], Any]) -> list[Any]:
    async with transaction() as db:
        return list((await db.scalars(select(tutor_reply.TutorTurn))).all())


@pytest.mark.usefixtures("fast_retries")
async def test_a_save_that_fails_every_time_ends_the_step_and_keeps_the_conversation_valid(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ai.scripts["tutor_rating"] = rated("weak")
    material_id = await started(client, ai)

    with monkeypatch.context() as patch:
        patch.setattr(teaching_reply, "record", refuse)
        failed = await send(client, material_id, "Energy.")
    again = await send(client, material_id, "Energy, again.")

    assert failed[-1] == {
        "type": "failed",
        "detail": "Suro's reply broke off. Send your message again.",
    }
    assert await tutor_jobs(empty_database) == ["tutor", *["tutor_rating", "tutor_move"] * 2]
    assert again[-1]["type"] == "replied"
    # The rating call of the retry starts from the conversation before the failed reply.
    assert len(tutor_requests(ai)[-2].messages) == 3
    assert len(await saved_turns(empty_database)) == 6


@pytest.mark.usefixtures("fast_retries")
async def test_an_end_of_the_step_that_fails_once_still_frees_the_step(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ai.scripts["tutor_rating"] = rated("weak")
    material_id = await started(client, ai)
    real = tutor_reply.end_step
    failures = [refuse]
    monkeypatch.setattr(
        tutor_reply, "end_step", lambda *args: (failures.pop() if failures else real)(*args)
    )

    replied = await send(client, material_id, "Energy.")
    async with empty_database.transaction() as db:
        step_started_at = (await db.scalars(select(Learner))).one().step_started_at
    again = await send(client, material_id, "Energy, again.")

    assert replied[-1]["type"] == "replied"
    assert step_started_at is None
    assert again[-1]["type"] == "replied"


class LeftAi(ScriptedAi):
    """Gives the first piece of a reply, and the rest only after the learner left."""

    def __init__(self) -> None:
        super().__init__()
        self.left = asyncio.Event()

    async def send(
        self, request: AiRequest, on_text: Callable[[str], None] | None = None
    ) -> AiReply:
        reply = await super().send(request)
        if on_text is None:
            return reply
        if request.messages[-1]["role"] == "user" and len(request.messages) > 1:
            on_text(reply.text()[:15])
            await self.left.wait()
            on_text(reply.text()[15:])
        return reply


# Before ASGI 2.4, the server reads a disconnect message. From 2.4, a send to the browser fails.
@pytest.mark.parametrize("spec_version", ["2.0", "2.4"])
async def test_a_learner_who_leaves_the_page_mid_reply_still_gets_the_reply_saved(
    empty_database: Database, clock: FixedClock, storage: LocalStorage, spec_version: str
) -> None:
    ai = LeftAi()
    outside = OutsideServices(ai=ai, clock=clock, storage=storage)
    async with open_client(empty_database, outside) as client:
        material_id = await started(client, ai)
    ai.scripts["tutor_rating"] = rated("weak")
    ai.scripts["tutor_move"] = [said("Cells make energy.")]
    app = create_app(empty_database, outside, web_origin="http://web.test", allowed_hosts=["x"])
    body = json.dumps({"text": "Energy."}).encode()
    shown = asyncio.Event()
    sent: list[bytes] = []
    asked = False

    async def receive() -> dict[str, Any]:
        nonlocal asked
        if not asked:
            asked = True
            return {"type": "http.request", "body": body, "more_body": False}
        await shown.wait()
        return {"type": "http.disconnect"}

    async def send_out(message: dict[str, Any]) -> None:
        if message["type"] == "http.response.body" and message.get("body"):
            if shown.is_set() and spec_version == "2.4":
                raise OSError("The browser is gone.")
            sent.append(message["body"])
            shown.set()

    path = MESSAGES.format(material_id)
    scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": spec_version},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "headers": [(b"host", b"x"), (b"content-type", b"application/json")],
        "client": ("127.0.0.1", 1),
        "server": ("x", 80),
    }
    async with asyncio.timeout(5):
        if spec_version == "2.4":
            # The first piece goes out. The next send fails once the AI goes on.
            call = asyncio.create_task(app(scope, receive, send_out))  # ty: ignore[invalid-argument-type]
            await shown.wait()
            ai.left.set()
            with pytest.raises(ClientDisconnect):
                await call
        else:
            await app(scope, receive, send_out)  # ty: ignore[invalid-argument-type]
    ai.left.set()

    # The reply goes on in a task of the server. No client closes after it, so the test waits.
    await app_tasks_ended()

    async with empty_database.transaction() as db:
        assert (await db.scalars(select(Learner))).one().step_started_at is None
    assert len(await saved_turns(empty_database)) == 6
    assert b"replied" not in b"".join(sent)
    assert await tutor_jobs(empty_database) == ["tutor", "tutor_rating", "tutor_move"]
