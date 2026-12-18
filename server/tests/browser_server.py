"""The server for the browser tests: real code, its own database, scripted outside services."""

import asyncio
import os
import tempfile
from collections.abc import Callable
from pathlib import Path

import uvicorn

from suro.app import create_app
from suro.database import Database
from suro.outside import BROKEN_OFF, TOO_LONG, AiReply, AiRequest, OutsideServices
from suro.outside.storage import LocalStorage
from tests.support import (
    FixedClock,
    Scripted,
    ScriptedAi,
    Streamed,
    ai_reply,
    concept,
    in_pieces,
    objective,
    prepare_test_database,
    split_json,
)
from tests.teaching_support import learner_words, tutor_json

# The first objective of a material with these words has four concepts, so that two strong
# answers bring the offer of the quiz before every concept is taught.
FOUR_CONCEPTS = b"Suro splits this in four"
FIRST_MESSAGE = "Cells make energy from food.\nWhat do cells make?"
PARTIAL = "Suro starts a reply that breaks"


def tutor_reply(request: AiRequest) -> Scripted:
    """The tutor's reply, from the words of the learner's message.

    "Suro rates this strong" and "Suro rates this weak" rate a practice answer. "Suro breaks
    this reply" breaks the reply off after its first words, and "Suro writes this slowly" waits a
    second between the pieces of the reply, or two seconds before it breaks off.
    """
    if len(request.messages) == 1:
        return Streamed(in_pieces(tutor_json(FIRST_MESSAGE)), ai_reply(tutor_json(FIRST_MESSAGE)))
    # The browser tests use the one-call form, so the last turn holds the learner's message.
    words = learner_words(request)
    slowly = "Suro writes this slowly" in words
    if "Suro breaks this reply" in words:
        broken = ai_reply("", stop_reason=BROKEN_OFF)
        return Streamed(['{"message": "' + PARTIAL], broken, 2 if slowly else 0)
    rating = "none"
    if "Suro rates this strong" in words:
        rating = "strong"
    elif "Suro rates this weak" in words:
        rating = "weak"
    reply = tutor_json(f"You wrote: {words}\nWhat do cells make from food?", rating)
    pause = 1 if slowly else 0
    return Streamed(in_pieces(reply, 4), ai_reply(reply), pause)


class BrowserAi(ScriptedAi):
    """Refuses the split of a material that holds the words "Suro fails this split".

    The words "Suro finds this too long" make the material too long for the model.
    """

    async def next_reply(self, request: AiRequest) -> Scripted:
        if request.job.startswith("tutor"):
            return tutor_reply(request)
        return await super().next_reply(request)

    async def send(
        self, request: AiRequest, on_text: Callable[[str], None] | None = None
    ) -> AiReply:
        data, _ = self.document(request)
        if request.job == "split" and b"Suro fails this split" in data:
            return ai_reply(stop_reason="refusal", refusal_category="cyber")
        if b"Suro finds this too long" in data:
            return ai_reply(stop_reason=TOO_LONG, attempts=[])
        if request.job == "split" and FOUR_CONCEPTS in data:
            first = objective("O1", [concept(f"C{n}") for n in range(1, 5)])
            return ai_reply(split_json([first, objective("O2", [concept("C5"), concept("C6")])]))
        return await super().send(request, on_text)


async def main() -> None:
    with tempfile.TemporaryDirectory() as folder:
        outside = OutsideServices(
            ai=BrowserAi(), clock=FixedClock(), storage=LocalStorage(Path(folder))
        )
        app = create_app(
            Database(await prepare_test_database("suro_browser_test")),
            outside,
            web_origin=os.environ["SURO_WEB_ORIGIN"],
            allowed_hosts=["127.0.0.1"],
        )
        port = int(os.environ["PORT"])
        await uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port)).serve()


asyncio.run(main())
