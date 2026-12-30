"""The server for the browser tests: real code, its own database, scripted outside services."""

import asyncio
import io
import json
import os
import re
import socket
import tempfile
import threading
from collections import Counter
from collections.abc import Callable
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

import uvicorn
from PIL import Image
from sqlalchemy import select

from suro.app import create_app
from suro.database import Database, refuse_inside_a_transaction
from suro.gap.again_reply import ASKED_AGAIN, NOT_CHECKED
from suro.gap.gap_reply import ASKS_NO_QUESTION, NEW_QUESTION
from suro.gap.side_question import SIDE_QUESTION
from suro.material import materials
from suro.models import Learner
from suro.outside import BROKEN_OFF, TOO_LONG, AiReply, AiRequest, OcrPage, OutsideServices
from suro.outside.storage import LocalStorage
from tests.assessment_support import write_asked
from tests.review_support import change_json, declined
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
from tests.teaching_support import learner_words, note_of, tutor_json

# The first objective of a material with these words has four concepts, so that two strong
# answers bring the offer of the quiz before every concept is taught.
FOUR_CONCEPTS = b"Suro splits this in four"
# The second objective of a material with these words builds on the first one.
BUILDS_ON = b"Suro builds the second on the first"
# A material with these words has three objectives, so that one still waits after two quizzes.
THREE_OBJECTIVES = b"Suro splits this in three"
# The first objective of a material with these words has no quiz question.
NO_QUIZ = b"Suro asks no quiz on the first"
# The session of a material with these words gets the name that follows them, up to the period.
NAMED = re.compile(rb"Suro names this ([^.]+)\.")
# Suro refuses to explain the concept that follows these words, such as C2. "Try again" works, but
# for a material with the words "at each try".
REFUSED_CONCEPT = re.compile(rb"Suro refuses to explain (C\d)")
# Suro refuses to write the first questions of the final assessment. "Try again" works.
NO_ASSESSMENT = b"Suro refuses the final questions"
# The question writer leaves out the "why" question of each procedure.
NO_WHY = b"Suro writes no final why question"
# Suro refuses to write a new question in place of one whose answer it could not check.
NO_NEW_QUESTION = b"Suro refuses each new question"
FIRST_MESSAGE = "Cells make energy from food.\nWhat do cells make?"
PARTIAL = "Suro starts a reply that breaks"
# The judge's hint on an answer with the words "Suro hints", for the first try and for a later one.
HINTS = (
    "Your answer leaves out where the energy comes from.",
    "Your answer must name what cells take in to make their energy.",
)
TRY = re.compile(r"This is try (\d) of")


def paced(reply: str, words: str) -> Scripted:
    """The reply as it streams, or as it breaks off, from the learner's words: see tutor_reply."""
    slowly = "Suro writes this slowly" in words
    if "Suro breaks this reply" in words:
        broken = ai_reply("", stop_reason=BROKEN_OFF)
        return Streamed(['{"message": "' + PARTIAL], broken, 2 if slowly else 0)
    pause = 1 if slowly else 0.1 if "Suro writes this for a moment" in words else 0
    return Streamed(in_pieces(reply, 4), ai_reply(reply), pause)


def gap_reply(request: AiRequest, note: str) -> Scripted | None:
    """The tutor's reply on a concept after the quiz, or None for any other call.

    It explains again and writes the question of the try, with the learner's words if any, which
    also pace the reply. After the last try, it teaches the concept in full and asks nothing. It
    repeats a side question.
    """
    said = request.messages[-1]["content"]
    words = f" You asked: {learner_words(request)}" if len(said) > 1 else ""
    if SIDE_QUESTION in note:
        reply = tutor_json(f"This is only about your question.{words}", asks=False)
    elif ASKED_AGAIN in note:
        reply = tutor_json("Now Suro can explain it: cells make energy. From what?")
    elif NOT_CHECKED in note:
        reply = tutor_json(
            "Suro could not check your answer, and that is no fault of yours.",
            asks=False,
            new_try=("In other words: what does a cell need?", "Food.", "The answer names food."),
        )
    elif NEW_QUESTION in note:
        match = TRY.search(note)
        number = match[1] if match else "?"
        question = f"Try {number}: a cell has no food for a day. What happens to its energy?"
        reply = tutor_json(
            f"Think of food as the fuel of a cell.{words}",
            asks=False,
            new_try=(question, "It makes less.", "The answer says that energy comes from food."),
        )
    elif ASKS_NO_QUESTION in note:
        reply = tutor_json("Here is the whole idea again: cells make energy from food.", asks=False)
    else:
        return None
    return paced(reply, words)


def tutor_reply(request: AiRequest) -> Scripted:
    """The tutor's reply, from the words of the learner's message.

    "Suro rates this strong" and "Suro rates this weak" rate a practice answer. "Suro breaks
    this reply" breaks the reply off after its first words, and "Suro writes this slowly" waits a
    second between the pieces of the reply, or two seconds before it breaks off. "Suro writes this
    for a moment" waits a tenth of a second between the pieces.
    """
    if len(request.messages) == 1:
        return Streamed(in_pieces(tutor_json(FIRST_MESSAGE)), ai_reply(tutor_json(FIRST_MESSAGE)))
    gap = gap_reply(request, note_of(request))
    if gap is not None:
        return gap
    words = learner_words(request)
    if request.job == "tutor_rating":
        rating = "none"
        if "Suro rates this strong" in words:
            rating = "strong"
        elif "Suro rates this weak" in words:
            rating = "weak"
        return ai_reply(tutor_json("", rating, asks=False))
    return paced(tutor_json(f"You wrote: {words}\nWhat do cells make from food?"), words)


async def judge_reply(request: AiRequest, broken: set[str]) -> Scripted:
    """The judge's verdict, from the words of the learner's answer.

    "Suro judges this probe" and "Suro judges this reteach" give that verdict with a reason.
    "Suro breaks this judge" breaks the call once for each material, so that the answer can be
    read again; `broken` holds the messages of the calls that broke. The answer after a read
    again gets a move on. "Suro refuses this judge" refuses the call. "Suro judges this slowly"
    waits two seconds first. Any other answer gets a move on.

    The hint repeats the reason, but for the words "Suro hints": then the judge gives a hint of
    its own, and a stronger one after the first try.
    "Suro hints with a hidden word" gives a hint with a word that the learner must never read.
    """
    text = request.messages[0]["content"][-1]["text"]
    if "Suro judges this slowly" in text:
        await asyncio.sleep(2)
    words = text.split("<answer>\n", 1)[1].rsplit("\n</answer>", 1)[0]
    if "Suro breaks this judge" in words and text not in broken:
        broken.add(text)
        return ConnectionError("Suro breaks this judge.")
    if "Suro refuses this judge" in words:
        return ai_reply(stop_reason="refusal", refusal_category="bio")
    verdict, reason = "move_on", "Nothing"
    if "Suro judges this probe" in words:
        verdict, reason = "probe", "Your answer said what cells make. It did not say from what."
    elif "Suro judges this reteach" in words:
        verdict, reason = "reteach", "Your answer said X. That is not correct, because Y."
    # The real judge always writes a hint. Here it repeats the reason.
    hint = reason
    if "Suro hints with a hidden word" in words:
        hint = "Your answer leaves a gap: it does not say where the energy comes from."
    elif "Suro hints" in words:
        match = TRY.search(text)
        hint = HINTS[0 if match is None or match[1] == "1" else 1]
    return ai_reply(json.dumps({"reason": reason, "verdict": verdict, "hint": hint}))


def change_reply(request: AiRequest) -> Scripted:
    """The reply to a request to change the objectives, from the words of the request.

    "Suro joins them" joins every concept in the first objective, and writes C1 again. "Suro
    declines this" and "Suro breaks this change" do what they say. Any other request changes
    nothing.
    """
    text = request.messages[0]["content"][-1]["text"]
    words = json.loads(text.split('{"learner_request": ', 1)[1].split("}\n", 1)[0])
    if "Suro declines this" in words:
        return ai_reply(declined("The material says nothing about nuclear fusion."))
    if "Suro breaks this change" in words:
        return ai_reply("", stop_reason=BROKEN_OFF)
    current = json.loads(text.split("<objectives>\n", 1)[1].split("\n</objectives>", 1)[0])
    kept = [
        {k: o[k] for k in ("id", "title", "from_material", "builds_on")}
        | {"concepts": [c["id"] for c in o["concepts"]]}
        for o in current
    ]
    if "Suro joins them" not in words:
        return ai_reply(change_json(*kept))
    joined = kept[0] | {
        "title": "Everything about cells",
        "builds_on": [],
        "concepts": ["N1", *[c for o in kept for c in o["concepts"]][1:]],
    }
    return ai_reply(change_json(joined, new=(concept("N1") | {"name": "A broader idea"},)))


class BrowserAi(ScriptedAi):
    """Breaks the reading check of a material that holds the words "Suro fails this reading".

    "Suro fails this split once" breaks only the first try of the split.
    "Suro refuses this split" refuses it, and "Suro refuses this split once" refuses only the first
    try. The words "Suro finds this too long" make the material too long for the model.
    "Suro reads this slowly" waits two seconds in the reading check, and four in the split.
    """

    def __init__(self) -> None:
        super().__init__()
        # The messages of the judge calls that broke, since the split of the last material. Each
        # browser test gives its own material, and the same words make the same message.
        self.broken_judges: set[str] = set()
        # The materials whose split was refused or broken once.
        self.stopped_splits: set[bytes] = set()
        # The pages whose first questions of the final assessment were refused.
        self.refused_writers: set[bytes] = set()
        # The calls on each message of the learner, by the words of the message and the job.
        self.message_calls: Counter[tuple[str, str]] = Counter()

    async def next_reply(self, request: AiRequest) -> Scripted:
        if request.job.startswith("tutor"):
            said = request.messages[-1]["content"][0].get("text", "")
            if said.startswith('{"learner_message"'):
                self.message_calls[learner_words(request), request.job] += 1
            data, _ = self.document(request)
            if len(request.messages) == 1 and b"Suro breaks the first start" in data:
                await asyncio.sleep(2 if b"first start slowly" in data else 0)
                return ai_reply("", stop_reason=BROKEN_OFF)
            if (refused := self.refused_explanation(request, data)) is not None:
                return refused
            if NO_NEW_QUESTION in data and NOT_CHECKED in note_of(request):
                return ai_reply("", stop_reason="refusal")
            return tutor_reply(request)
        if request.job == "judge":
            return await judge_reply(request, self.broken_judges)
        if request.job == "question_writer":
            data, _ = self.document(request)
            await asyncio.sleep(2 if b"the final questions slowly" in data else 0.3)

            if NO_ASSESSMENT in data and data not in self.refused_writers:
                self.refused_writers.add(data)
                return ai_reply("", stop_reason="refusal")
            reply = write_asked(request, prefix="")
            if NO_WHY in data:
                questions = json.loads(reply.text())["questions"]
                asked = [q for q in questions if q["asks"] != "why"]
                return ai_reply(json.dumps({"questions": asked}))
            return reply
        if request.job == "objective_change":
            await asyncio.sleep(0.3)
            return change_reply(request)
        return await super().next_reply(request)

    def refused_explanation(self, request: AiRequest, data: bytes) -> Scripted | None:
        """A refusal of the first call that explains the concept that the material names."""
        match = REFUSED_CONCEPT.search(data)
        if match is None:
            return None
        name = f"Concept {match[1].decode()}"
        note = note_of(request)
        if not re.search(f'[Ee]xplain (?:the (?:first |next )?concept,? )?"{name}"', note):
            return None
        # "Try again" can explain it.
        if ASKED_AGAIN in note and b"at each try" not in data:
            return None
        return Streamed(['{"message": "' + PARTIAL], ai_reply("", stop_reason="refusal"), 0.2)

    async def send(
        self, request: AiRequest, on_text: Callable[[str], None] | None = None
    ) -> AiReply:
        # The judge's request holds no document.
        if request.job == "judge":
            return await super().send(request, on_text)
        if request.job == "split":
            self.broken_judges.clear()
        data, _ = self.document(request)
        if request.job in ("reading_check", "split") and b"Suro reads this slowly" in data:
            await asyncio.sleep(4 if request.job == "split" else 2)
        if request.job == "reading_check" and b"Suro fails this reading" in data:
            return ai_reply("", stop_reason=BROKEN_OFF)
        fails = request.job == "split" and b"Suro fails this split once" in data
        if fails and data not in self.stopped_splits:
            self.stopped_splits.add(data)
            return ai_reply("", stop_reason=BROKEN_OFF)
        refuses = request.job == "split" and b"Suro refuses this split" in data
        if refuses and (b"split once" not in data or data not in self.stopped_splits):
            self.stopped_splits.add(data)
            return ai_reply("", stop_reason="refusal", refusal_category="cyber")
        if b"Suro finds this too long" in data:
            return ai_reply(stop_reason=TOO_LONG, attempts=[])
        if request.job == "split" and FOUR_CONCEPTS in data:
            first = objective("O1", [concept(f"C{n}") for n in range(1, 5)])
            return ai_reply(split_json([first, objective("O2", [concept("C5"), concept("C6")])]))
        if request.job == "split" and BUILDS_ON in data:
            first = objective("O1", [concept("C1", "fact_or_definition"), concept("C2")])
            second = objective("O2", [concept("C3"), concept("C4")], builds_on=("C1",))
            return ai_reply(split_json([first, second]))
        if request.job == "split" and THREE_OBJECTIVES in data:
            first = objective("O1", [concept("C1", "fact_or_definition"), concept("C2")])
            second = objective("O2", [concept("C3"), concept("C4")])
            return ai_reply(split_json([first, second, objective("O3", [concept("C5")])]))
        if request.job == "split" and NO_QUIZ in data:
            bare = [concept(name) | {"questions": []} for name in ("C1", "C2")]
            second = objective("O2", [concept("C3"), concept("C4")])
            return ai_reply(split_json([objective("O1", bare), second]))
        if request.job == "split" and (named := NAMED.search(data)):
            return ai_reply(split_json(session_name=named[1].decode()))
        return await super().send(request, on_text)


class BrowserOcr:
    """The color of a page chooses the reply: a green page has a text, the OCR of a red one fails,
    and any other page has no text."""

    async def read(self, image: bytes) -> OcrPage:
        refuse_inside_a_transaction()
        page = Image.open(io.BytesIO(image)).convert("RGB").resize((1, 1))
        red, green, blue = page.tobytes()
        if red > max(green, blue) + 40:
            raise ConnectionError("The scripted OCR fails.")
        if green > max(red, blue) + 40:
            return OcrPage("Cells make energy from food. Cells need oxygen.", 0.99)
        return OcrPage("", 0.0)


class RunningClock(FixedClock):
    """Two requests never start at the same time, as with the real clock."""

    def now(self) -> datetime:
        self.time += timedelta(milliseconds=1)
        return self.time


def stop_with_stdin(server: uvicorn.Server) -> None:
    """Stops the server when its input closes, so also when the worker that started it crashed.

    A worker cannot stop it by its process: that process is `uv`, and on Windows, Python goes on.
    """
    while os.read(0, 1024):
        pass
    server.should_exit = True


async def main() -> None:
    host = "127.0.0.1"
    port = int(os.environ["PORT"])
    # The port comes first. When another server holds it, this one stops here, before it deletes
    # the database of the other one. create_server sets SO_REUSEADDR only where it is safe: on
    # Windows, it would let two servers share the port.
    with socket.create_server((host, port)) as port_socket, tempfile.TemporaryDirectory() as folder:
        # A long run of the random orders would use up the budget of a month.
        materials.OWNER_BUDGET = Decimal(1_000_000)
        ai = BrowserAi()
        outside = OutsideServices(
            ai=ai,
            clock=RunningClock(),
            storage=LocalStorage(Path(folder)),
            ocr=BrowserOcr(),
        )
        # Each worker of the browser tests has its own port, so it has its own database too.
        database = Database(await prepare_test_database(f"suro_browser_{port}_test"))
        app = create_app(
            database,
            outside,
            web_origin=os.environ["SURO_WEB_ORIGIN"],
            allowed_hosts=[host],
        )

        @app.get("/test/busy")
        async def busy() -> bool:
            """Whether a step of the learner still runs, such as a reading or a tutor's reply."""
            async with database.transaction() as db:
                steps = await db.scalars(select(Learner.step_started_at))
                return any(step is not None for step in steps)

        @app.get("/test/tutor-calls")
        async def tutor_calls(message: str) -> dict[str, int]:
            """The tutor's calls about the learner's message with exactly these words, by job."""
            return {
                job: count for (words, job), count in ai.message_calls.items() if words == message
            }

        # A test can end while a reply still streams, so the stop does not wait for it.
        config = uvicorn.Config(app, timeout_graceful_shutdown=1)
        server = uvicorn.Server(config)
        # Not for a start by hand: in the background, the input is closed from the start.
        if "STOP_WITH_STDIN" in os.environ:
            threading.Thread(target=stop_with_stdin, args=(server,), daemon=True).start()
        await server.serve(sockets=[port_socket])


asyncio.run(main())
