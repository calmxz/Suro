"""Plays the learner for a paid run: one request, then the reply. See docs/agents/paid-run.md.

Run it in server/: uv run python -m tests.paid_run <action> ...
  server [<job>=<model>:<effort> ...]    starts the server on the copy of the main database. A job
                                         with no choice runs as in the server's own code
  sessions                               lists each session, and the objective that opens next
  give <text file>                       gives a material
  material <id>                          shows the material and its state
  wait <id>                              waits until Suro has read the material
  change <id>                            sends the request on stdin to change the objectives
  order <id> <objective id> ...          puts the objectives in this order
  remove <id> <objective id> [back]      removes an objective, or puts it back
  types <id> [type ...]                  prefers these types of practice question
  know <id> <objective id>               goes to the quiz of the objective, with no teaching
  start <id>                             starts the first or the next objective
  say <id>                               sends the message on stdin to the tutor
  view <id> [full]                       shows the teaching view
  offer <id> accept|refuse               answers the offer of the quiz
  quiz-start <id>                        starts the quiz
  answer <id> <question id>              sends the answer on stdin
  answers <id> <json file>               answers the whole quiz: {question id: answer}
  break <id>                             takes a break after a quiz
  gap-work <id> <concept id>             works on a gap
  gap-explain <id> [skip]                sends what is unclear on stdin, or skips it
  gap-answer <id>                        sends the answer of the new try on stdin
  gap-ask <id>                           asks the side question on stdin, before that answer
  gap-later <id>                         comes back to the gap later
  again <id> <concept id>                tries a concept again after a refusal
  assess <id>                            starts the final assessment on the next objective
  assess-answer <id>                     sends the answer on stdin to its open question
  assess-answers <id> <json file>        answers the objective in work: {question id: answer}
  check <id> <concept id>                starts a new check of a concept: then assess-answers
  assess-again <id>                      has its broken answers read again
  cost <since id>                        shows the AI calls after this line of the ledger
"""

import io
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, get_args

import httpx
import uvicorn
from sqlalchemy import make_url

from suro.assessment import question_writer
from suro.doubt import doubt_check
from suro.judge import judge
from suro.ledger import PRICES
from suro.material import reading, split
from suro.outside import Effort
from suro.review import objective_change
from suro.settings import COPY_DATABASE, LOCAL_DATABASE_URL
from suro.tutor import tutor

PORT = 8000
# Where the server's code holds the model and the effort of each job. The reading has those of its
# second try too, and the tutor those of its rating and move.
JOBS: dict[str, Any] = {
    "reading_check": reading,
    "split": split,
    "objective_change": objective_change,
    "doubt_check": doubt_check,
    "tutor": tutor,
    "judge": judge,
    "question_writer": question_writer,
}
BASE = f"http://127.0.0.1:{PORT}/api/materials"
# Seconds to wait for the judge after an answer.
READING_LIMIT = 120
POLL_SECONDS = 2
# Outside the repo: the log holds each request and each reply.
LOG = Path(tempfile.gettempdir()) / "suro-paid-run" / "requests.jsonl"


def log(action: str, sent: object, status: int, got: object) -> None:
    line = {"at": datetime.now(UTC).isoformat(), "action": action, "sent": sent, "status": status}
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("a", encoding="utf-8") as file:
        file.write(json.dumps({**line, "got": got}, ensure_ascii=False) + "\n")


def choose(choice: str) -> None:
    """Sets the model and the effort of a job in this process only: split=claude-sonnet-5-6:low."""
    job, _, setting = choice.partition("=")
    model, _, effort = setting.partition(":")
    if job not in JOBS or model not in PRICES or effort not in get_args(Effort):
        sys.exit(
            f"Unknown choice {choice}. Give <job>=<model>:<effort>, with a job of "
            f"{', '.join(JOBS)}, a model of the price list in ledger.py, and an effort of "
            f"{', '.join(get_args(Effort))}."
        )
    JOBS[job].MODEL, JOBS[job].EFFORT = model, effort


def serve() -> None:
    """Starts the server on the copy. A setting in the command could be forgotten: see ADR 0023."""
    url = make_url(LOCAL_DATABASE_URL).set(database=COPY_DATABASE)
    os.environ["SURO_DATABASE_URL"] = url.render_as_string(hide_password=False)
    uvicorn.run("suro.main:app", port=PORT)


def show(view: dict[str, Any]) -> None:
    """The parts of the teaching view that the run needs."""
    print("state:", view.get("state"), "| writing:", view.get("writing"))
    print("quiz:", json.dumps(view.get("quiz"), indent=1, ensure_ascii=False))
    print("gap:", json.dumps(view.get("gap"), ensure_ascii=False))
    print("assessment:", json.dumps(view.get("assessment"), indent=1, ensure_ascii=False))
    print("next:", json.dumps(view.get("next"), ensure_ascii=False))
    turns = view.get("turns") or []
    if turns:
        print("last turn:", json.dumps(turns[-1], ensure_ascii=False)[:1500])


def why_no_next(state: str, view: dict[str, Any]) -> str:
    """Why the teaching view names no next objective. The server decides that it names none."""
    if state != "ready":
        return "none, because the material is not ready"
    if view["every_objective_done"]:
        return "none, because every objective is done"
    if view["state"] == "not_started":
        # A start opens the first objective, and the view does not say which one that is.
        return "not named, because the teaching has not started: see the action material"
    if view["gap"] is not None:
        return "none, because the learner works on a gap"
    if view["try_again_on"] is not None:
        return "none, because the learner tries a concept again"
    return "none, because the teaching or a quiz is not over"


def sessions(client: httpx.Client) -> None:
    """Prints each session of the copy, with what the server says that a start opens next."""
    # A model wrote the names and the titles. `repr` escapes their control characters.
    for session in client.get(BASE).raise_for_status().json():
        view = client.get(f"{BASE}/{session['id']}/teaching").raise_for_status().json()
        print(session["id"], repr(session["session_name"]))
        material = client.get(f"{BASE}/{session['id']}").raise_for_status().json()
        unreadable = [page["number"] for page in material["unreadable_pages"]]
        print("  material:", session["state"], "| archived:", session["archived"])
        print("  readable pages:", material["has_readable_pages"], "| unreadable:", unreadable)
        print("  state:", view["state"], "| writing:", view["writing"])
        if (following := view["next"]) is None:
            print("  next:", why_no_next(session["state"], view))
        else:
            title, quiz = repr(following["title"]), following["can_quiz"]
            print("  next:", following["id"], title, "| straight to its quiz:", quiz)
        print()


def stream(client: httpx.Client, action: str, url: str, body: dict[str, Any] | None) -> None:
    """Sends a request whose reply streams, and prints the wait for the first text."""
    pieces = 0
    events = []
    sent = time.monotonic()
    with client.stream("POST", url, json=body) as answer:
        if answer.status_code != 200:
            refusal = answer.read().decode()
            log(action, body, answer.status_code, refusal)
            print("REFUSED", answer.status_code, refusal)
            return
        for line in answer.iter_lines():
            if not line:
                continue
            event = json.loads(line)
            if event["type"] == "text":
                if pieces == 0:
                    print(f"first text after {time.monotonic() - sent:.1f} s")
                pieces += 1
            else:
                events.append(event)
                print(f"[{pieces} text pieces streamed]")
                print(f"last event after {time.monotonic() - sent:.1f} s")
                if event["type"] == "replied":
                    show(event["teaching"])
                else:
                    print(json.dumps(event, indent=1, ensure_ascii=False))
    log(action, body, 200, events)


def cost(since: int) -> None:
    """Prints each AI call after this line of the ledger, and what they cost together."""
    calls = (
        "select id, material_id, job, model_served, effort, input_tokens, output_tokens, thinking_tokens, "
        "cache_write_tokens, cache_read_tokens, round(cost, 4) as cost, stop_reason "
        f"from ledger_lines where id > {since} order by id"
    )
    total = (
        f"select max(id) as last_id, round(sum(cost) filter (where id > {since}), 4) as total "
        "from ledger_lines"
    )
    psql = f"docker compose exec -T database psql -U suro -d {COPY_DATABASE}"
    subprocess.run([*psql.split(), "-c", calls, "-c", total], check=True)


def what_is_left(part: str, shown: dict[str, Any], sent: int) -> str | None:
    """What the agent must know when no question is open. None: nothing."""
    if shown.get("reading") or shown.get("writing_lost_at"):
        return (
            f"STILL READING, OR WRITING A QUESTION, after {READING_LIMIT} s: run this action again"
        )
    if unread := shown.get("unread"):
        again = "run assess-again" if part == "assessment" else "send POST quiz/read-again"
        return f"NOT READ, {unread} of the answers: {again}, and then run this action again"
    if shown.get("needs_question"):
        return "NOT OVER, a new question is needed: run assess, which is a paid call"
    if not sent:
        return "NOTHING SENT: no question was open"
    return None


def answer_all(client: httpx.Client, action: str, path: str, answers: dict[str, str]) -> None:
    """Answers each open question of the quiz or of the assessment, until none is left.

    It waits for the judge, because a verdict can bring one more question.
    """
    part = "quiz" if action == "answers" else "assessment"
    view = client.get(f"{path}/teaching").raise_for_status().json()
    sent = 0
    # A lost call of the judge never ends the reading.
    end = time.monotonic() + READING_LIMIT
    while True:
        shown = view.get(part) or {}
        if question := shown.get("question"):
            text = answers.get(str(question["id"]))
            if text is None:
                print("NO ANSWER in the file for this question:", json.dumps(question))
                # A model wrote the question. `repr` escapes its control characters.
                print(repr(view["turns"][-1]["text"]))
                return
            body = {"question_id": question["id"], "text": text}
            answer = client.post(f"{path}/{part}/answers", json=body)
            view = answer.json()
            log(action, body, answer.status_code, view)
            if answer.status_code != 200:
                print("REFUSED", answer.status_code, answer.text)
                return
            sent += 1
            end = time.monotonic() + READING_LIMIT
        elif (shown.get("reading") or shown.get("writing_lost_at")) and time.monotonic() < end:
            time.sleep(POLL_SECONDS)
            view = client.get(f"{path}/teaching").raise_for_status().json()
        else:
            break
    log(action, None, 200, view)
    show(view)
    if left := what_is_left(part, shown, sent):
        print(left)


def main() -> None:
    if sys.argv[1:2] == ["server"]:
        for choice in sys.argv[2:]:
            choose(choice)
        serve()
        return
    if len(sys.argv) < 3 and sys.argv[1:] != ["sessions"]:
        sys.exit(__doc__)
    # The console of Windows does not use UTF-8, and a learner can write in any language.
    for stream_of_text in (sys.stdin, sys.stdout):
        if isinstance(stream_of_text, io.TextIOWrapper):
            stream_of_text.reconfigure(encoding="utf-8")
    action = sys.argv[1]
    if action == "cost":
        cost(int(sys.argv[2]))
        return
    with httpx.Client(timeout=1500) as client:
        if action == "sessions":
            sessions(client)
            return
        if action == "give":
            text = Path(sys.argv[2]).read_text(encoding="utf-8")
            answer = client.post(f"{BASE}/text", json={"text": text})
            log(action, sys.argv[2], answer.status_code, answer.json())
            print(answer.status_code, answer.text)
            return
        path = f"{BASE}/{sys.argv[2]}"
        body: dict[str, Any] | None
        if action == "material":
            answer = client.get(path)
            print(answer.status_code, json.dumps(answer.json(), indent=1, ensure_ascii=False))
            return
        if action == "wait":
            while (state := client.get(path).json()["state"]) == "reading":
                time.sleep(POLL_SECONDS)
            print(state)
            return
        if action == "view":
            answer = client.get(f"{path}/teaching")
            log(action, None, answer.status_code, answer.json())
            if len(sys.argv) > 3:
                print(json.dumps(answer.json(), indent=1, ensure_ascii=False))
            else:
                show(answer.json())
            return
        if action in ("answers", "assess-answers"):
            # PowerShell 5.1 writes a byte order mark, which "utf-8" would keep.
            answers = json.loads(Path(sys.argv[3]).read_text(encoding="utf-8-sig"))
            answer_all(client, action, path, answers)
            return
        if action == "start":
            stream(client, action, f"{path}/teaching/start", None)
            return
        if action == "assess":
            stream(client, action, f"{path}/assessment/start", None)
            return
        if action == "say":
            stream(client, action, f"{path}/teaching/messages", {"text": sys.stdin.read().strip()})
            return
        if action == "gap-explain":
            text = None if sys.argv[3:] == ["skip"] else sys.stdin.read().strip()
            concept_id = client.get(f"{path}/teaching").json()["gap"]["concept_id"]
            body = {"concept_id": concept_id, "text": text}
            stream(client, action, f"{path}/gap/explain", body)
            return
        if action == "gap-ask":
            question_id = client.get(f"{path}/teaching").json()["gap"]["question_id"]
            body = {"question_id": question_id, "text": sys.stdin.read().strip()}
            stream(client, action, f"{path}/gap/ask", body)
            return
        if action == "check":
            stream(client, action, f"{path}/assessment/check", {"concept_id": int(sys.argv[3])})
            return
        if action == "again":
            stream(client, action, f"{path}/gap/again", {"concept_id": int(sys.argv[3])})
            return
        review = f"{path}/objectives"
        if action in ("change", "order", "remove", "types"):
            if action == "change":
                url, body = f"{review}/change", {"text": sys.stdin.read().strip()}
            elif action == "order":
                url, body = f"{review}/order", {"objective_ids": [int(i) for i in sys.argv[3:]]}
            elif action == "remove":
                removed = sys.argv[4:] != ["back"]
                url, body = (
                    f"{review}/removed",
                    {"objective_id": int(sys.argv[3]), "removed": removed},
                )
            else:
                url, body = f"{review}/question-types", {"types": sys.argv[3:]}
            answer = client.post(url, json=body)
            got = answer.json()
            while (got.get("change") or {}).get("state") == "running":
                time.sleep(POLL_SECONDS)
                got = client.get(path).json()
            log(action, body, answer.status_code, got)
            print(answer.status_code, json.dumps(got, indent=1, ensure_ascii=False))
            return
        if action == "know":
            url, body = f"{review}/know", {"objective_id": int(sys.argv[3])}
        elif action == "offer":
            url, body = f"{path}/teaching/offer", {"accept": sys.argv[3] == "accept"}
        elif action == "quiz-start":
            url, body = f"{path}/quiz/start", None
        elif action == "answer":
            body = {"question_id": int(sys.argv[3]), "text": sys.stdin.read().strip()}
            url = f"{path}/quiz/answers"
        elif action == "assess-answer":
            question = client.get(f"{path}/teaching").json()["assessment"]["question"]
            body = {"question_id": question["id"], "text": sys.stdin.read().strip()}
            url = f"{path}/assessment/answers"
        elif action == "assess-again":
            url, body = f"{path}/assessment/read-again", None
        elif action == "break":
            url, body = f"{path}/quiz/break", None
        elif action == "gap-work":
            url, body = f"{path}/gap/work", {"concept_id": int(sys.argv[3])}
        elif action == "gap-answer":
            question_id = client.get(f"{path}/teaching").json()["gap"]["question_id"]
            body = {"question_id": question_id, "text": sys.stdin.read().strip()}
            url = f"{path}/gap/answers"
        elif action == "gap-later":
            url, body = f"{path}/gap/later", None
        else:
            sys.exit(__doc__)
        answer = client.post(url, json=body)
        log(action, body, answer.status_code, answer.json())
        if answer.status_code != 200:
            print("REFUSED", answer.status_code, answer.text)
            return
        show(answer.json())


if __name__ == "__main__":
    main()
