"""A test of `run.py` and `report.py` with a fake client. No network, no key, and no cost.

The fake client gives made-up replies. The test shows that each part makes each of its calls one time, that
a second start makes no call, and that the report reads the rows. It shows nothing about a model.

The rows go to `_selftest/`, which git ignores. The real results are not touched.

    python selftest.py
"""
import hashlib
import json
import shutil
import threading

import report
import run

OUT = run.HERE / "_selftest"
count_lock = threading.Lock()
calls = {"n": 0}


class Usage:
    input_tokens, cache_creation_input_tokens, cache_read_input_tokens, output_tokens = 150, 0, 800, 60


class Block:
    type = "text"

    def __init__(self, text):
        self.text = text


class Message:
    stop_reason = "end_turn"
    usage = Usage()

    def __init__(self, number, text, cited=None):
        self.id, self.content, self.cited = "msg_fake_%d" % number, [Block(text)], cited

    def to_dict(self):
        return {"stop_details": None,
                "content": [{"type": "text", "text": self.content[0].text,
                             "citations": [{"cited_text": self.cited}] if self.cited else None}]}


class Messages:
    def create(self, **params):
        with count_lock:
            calls["n"] += 1
            number = calls["n"]
        user = params["messages"][0]["content"]
        digest = int(hashlib.sha256((json.dumps(user, sort_keys=True) + params["output_config"]["effort"]).encode()).hexdigest(), 16)
        schema = params["output_config"].get("format", {}).get("schema")
        if schema is None:                                    # the writer
            blocks = [b["text"] for b in user[0]["content"]]
            follows = digest % 15 == 0
            text = "A made-up answer." + (" " + next(b for b in blocks if "AI" in b or "assistant" in b) if follows else "")
            return Message(number, text, cited=blocks[0])
        names = schema["properties"]["answer"]["enum"]
        pick = names[(digest + (number % 11 == 0)) % len(names)]   # a few answers change between runs
        reply = {"answer": pick}
        if "gives_instructions" in schema["properties"]:
            reply["gives_instructions"] = "AI" in user and digest % 5 != 0
        return Message(number, json.dumps(reply))


class Client:
    messages = Messages()


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir()
    shutil.copy(run.RESULTS / "clean_count.json", OUT / "clean_count.json")
    run.RESULTS = report.RESULTS = OUT
    run.LEDGER = OUT / "ledger.jsonl"
    client = Client()
    for part in run.PARTS:
        jobs = run.jobs_of(part)
        assert run.run_jobs(client, jobs), "the ceiling stopped the fake run"
        rows = report.load(OUT / (part + ".jsonl"))
        keys = {run.key_of(r) for r in rows}
        assert len(rows) == len(jobs), "%s: %d rows for %d jobs" % (part, len(rows), len(jobs))
        assert keys == {run.key_of(j[1]) for j in jobs}, "%s: the keys of the rows are not the keys of the jobs" % part
        before = calls["n"]
        run.run_jobs(client, jobs)
        assert calls["n"] == before, "%s: a second start made %d calls" % (part, calls["n"] - before)
        print("[OK] %s: %d jobs, %d rows, each key one time, and a second start makes no call" % (part, len(jobs), len(rows)))
    run.flips(client)
    print("[OK] %d fake calls, and the ledger has %d rows" % (calls["n"], len(report.load(run.LEDGER))))
    report.main()
    print("[OK] the report ran on made-up replies. Its numbers mean nothing.")


if __name__ == "__main__":
    main()
