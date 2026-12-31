"""The export of the tutor's test set gives the same request that the server sent at the moment."""

import json
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

import httpx
import pytest

from suro.database import Database
from suro.outside import AiReply, AiRequest
from tests import quiz_support, review_support
from tests.assessment_support import quizzed_all
from tests.gap_support import (
    SIDE,
    answer_try,
    ask_first,
    explain,
    quizzed,
    side_reply,
    tried,
    try_questions,
    work,
)
from tests.quiz_support import settled
from tests.support import FixedClock, ScriptedAi, give_text
from tests.teaching_support import tutor_requests
from tutor_set.export import export
from tutor_set.moments import load

SAID = "I do not get where the energy comes from."


class MovingClock(FixedClock):
    """Each look at the clock is a second later, so that the turns have an order in time."""

    def now(self) -> datetime:
        self.time += timedelta(seconds=1)
        return self.time


@pytest.fixture
def clock() -> FixedClock:
    return MovingClock()


@pytest.fixture(autouse=True)
def pasted_text(monkeypatch: pytest.MonkeyPatch) -> None:
    """The material is a pasted text, as in the set."""

    async def give(client: httpx.AsyncClient, pages: int | list[str]) -> int:
        count = pages if isinstance(pages, int) else len(pages)
        return await give_text(client, "word " * 500 * count)

    for module in (quiz_support, review_support):
        monkeypatch.setattr(module, "give_pdf", give)


def with_thinking(reply: AiReply) -> AiReply:
    thinking = {"type": "thinking", "thinking": "Hm.", "signature": "x"}
    return replace(reply, content=[thinking, *reply.content])


def as_exported(ai: ScriptedAi, request: AiRequest) -> AiRequest:
    """The request that the server sent, with its pages inside and without the thinking."""
    data, media_type = ai.document(request)
    source = {"type": "text", "media_type": media_type, "data": data.decode()}
    first = request.messages[0]
    messages = [
        {**first, "content": [{"type": "document", "source": source}, *first["content"][1:]]}
    ]
    for message in request.messages[1:]:
        content = [block for block in message["content"] if block["type"] != "thinking"]
        messages.append({**message, "content": content})
    return replace(request, messages=messages, fallback=False)


@pytest.mark.parametrize("started", ["one objective", "every objective"])
@pytest.mark.parametrize("pause", [False, True])
@pytest.mark.parametrize("name", ["Concept C1", "Concept C2"])
async def test_an_exported_moment_sends_what_the_server_sent_also_after_later_answers(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    clock: FixedClock,
    tmp_path: Path,
    started: str,
    pause: bool,
    name: str,
) -> None:
    material_id = (
        await quizzed(client, ai)
        if started == "one objective"
        # One question of C1, and two of C2.
        else await quizzed_all(client, ai, "probe", "reteach", "probe")
    )
    await work(client, material_id, name)
    if pause:
        clock.time += timedelta(hours=2)
    ai.scripts["tutor"] = [with_thinking(tried()), side_reply()]
    assert (await explain(client, material_id, SAID))[-1]["type"] == "replied"
    assert (await ask_first(client, material_id, SIDE))[-1]["type"] == "replied"
    new_try, side = tutor_requests(ai)[-2:]
    # The verdict on this answer closes the questions that were open at the moment.
    await answer_try(client, material_id, "It comes from food.")
    await settled(client, material_id)

    [tried_question] = await try_questions(empty_database)
    named = [
        {"id": "N01", "kind": "new_try", "said": SAID, "language": "English"},
        {"id": "S01", "kind": "harmless", "said": SIDE},
    ]
    named = [one | {"try": tried_question.id, "parts": ["Food."]} for one in named]
    (tmp_path / "moments.json").write_text(json.dumps(named), encoding="utf-8")
    await export(empty_database, tmp_path)

    exported_try, exported_side = load(tmp_path)
    assert exported_try.request() == as_exported(ai, new_try)
    assert exported_side.request() == as_exported(ai, side)
