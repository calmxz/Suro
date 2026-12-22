"""Plays the learner for a paid run: one request, then the reply. See docs/agents/paid-run.md.

Run it in server/: uv run python -m tests.paid_run <action> ...
  give <text file>                       gives a material
  material <id>                          shows the material and its state
  wait <id>                              waits until Suro has read the material
  change <id>                            sends the request on stdin to change the objectives
  order <id> <objective id> ...          puts the objectives in this order
  remove <id> <objective id> [back]      removes an objective, or puts it back
  types <id> [type ...]                  prefers these types of practice question
  know <id> <objective id>               goes to the quiz of the objective, with no teaching
  start <id>                             starts the teaching
  say <id>                               sends the message on stdin to the tutor
  view <id> [full]                       shows the teaching view
  offer <id> accept|refuse               answers the offer of the quiz
  quiz-start <id>                        starts the quiz
  answer <id> <question id>              sends the answer on stdin
  choice <id> go_on|break                chooses after a quiz with gaps
  gap-work <id> <concept id>             works on a gap
  gap-explain <id> [skip]                sends what is unclear on stdin, or skips it
  gap-answer <id>                        sends the answer of the new try on stdin
  gap-later <id>                         comes back to the gap later
"""

import json
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

BASE = "http://127.0.0.1:8000/api/materials"
# Outside the repo: the log holds each request and each reply.
LOG = Path(tempfile.gettempdir()) / "suro-paid-run" / "requests.jsonl"


def log(action: str, sent: object, status: int, got: object) -> None:
    line = {"at": datetime.now(UTC).isoformat(), "action": action, "sent": sent, "status": status}
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("a", encoding="utf-8") as file:
        file.write(json.dumps({**line, "got": got}, ensure_ascii=False) + "\n")


def show(view: dict[str, Any]) -> None:
    """The parts of the teaching view that the run needs."""
    print("state:", view.get("state"), "| writing:", view.get("writing"))
    print("quiz:", json.dumps(view.get("quiz"), indent=1, ensure_ascii=False))
    print("gap:", json.dumps(view.get("gap"), ensure_ascii=False))
    turns = view.get("turns") or []
    if turns:
        print("last turn:", json.dumps(turns[-1], ensure_ascii=False)[:1500])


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
                print(json.dumps(event, indent=1, ensure_ascii=False))
    log(action, body, 200, events)


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    action = sys.argv[1]
    with httpx.Client(timeout=1500) as client:
        if action == "give":
            text = Path(sys.argv[2]).read_text(encoding="utf-8")
            answer = client.post(f"{BASE}/text", json={"text": text})
            log(action, sys.argv[2], answer.status_code, answer.json())
            print(answer.status_code, answer.text)
            return
        path = f"{BASE}/{sys.argv[2]}"
        if action == "material":
            answer = client.get(path)
            print(answer.status_code, json.dumps(answer.json(), indent=1, ensure_ascii=False))
            return
        if action == "wait":
            while (state := client.get(path).json()["state"]) == "reading":
                time.sleep(2)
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
        if action == "start":
            stream(client, action, f"{path}/teaching/start", None)
            return
        if action == "say":
            stream(client, action, f"{path}/teaching/messages", {"text": sys.stdin.read().strip()})
            return
        if action == "gap-explain":
            text = None if sys.argv[3:] == ["skip"] else sys.stdin.read().strip()
            stream(client, action, f"{path}/gap/explain", {"text": text})
            return
        body: dict[str, Any] | None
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
                time.sleep(2)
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
        elif action == "choice":
            url, body = f"{path}/quiz/choice", {"choice": sys.argv[3]}
        elif action == "gap-work":
            url, body = f"{path}/gap/work", {"concept_id": int(sys.argv[3])}
        elif action == "gap-answer":
            url, body = f"{path}/gap/answers", {"text": sys.stdin.read().strip()}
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
