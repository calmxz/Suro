"""The command that runs the test set of the judge, with a scripted batch."""

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from judge_set import __main__ as command
from judge_set.answers import SET_FOLDER, load
from judge_set.report import LINES
from suro import judge
from suro.outside import AiReply, AiRequest, Attempt
from tests.support import FixedClock, ai_reply

ANSWERS = {
    "full": ("Water moves to the salty side.", ["move_on"]),
    "flawed": ("Salt moves to the water.", ["reteach"]),
    "side_error": ("Water moves to the salty side. It needs light.", ["probe"]),
}


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    """A set of three answers to one question on pages 2 and 3."""
    question = {
        "material": "cells",
        "concept": "Osmosis",
        "pages": [2, 3],
        "question": "Which way does the water move?",
        "criterion": "Water moves to the salty side.",
        "quote": "Water moves.",
        "answers": [
            {"kind": kind, "answer": text, "correct": correct}
            for kind, (text, correct) in ANSWERS.items()
        ],
    }
    (tmp_path / "questions").mkdir()
    (tmp_path / "questions" / "cells-C1-1.json").write_text(json.dumps(question), encoding="utf-8")
    (tmp_path / "pages" / "cells").mkdir(parents=True)
    for number in (2, 3):
        (tmp_path / "pages" / "cells" / f"{number}.txt").write_text(f"Text {number}.")
    return tmp_path


def verdict(value: str, reason: str = "Nothing") -> AiReply:
    text = json.dumps({"reason": reason, "verdict": value, "hint": "Nothing"})
    # $0.004 for the input and $0.001 for the output, at the price of a direct call.
    return ai_reply(text, attempts=[Attempt("claude-sonnet-5-5", 2000, 100, 0, 0)])


class ScriptedBatches:
    """Gives each kind of answer its scripted reply. It is in progress for `polls` looks."""

    def __init__(self, polls: int = 0, **by_kind: AiReply | str) -> None:
        self.polls = polls
        self.by_kind: dict[str, AiReply | str] = {
            "full": verdict("move_on"),
            "flawed": verdict("reteach"),
            "side_error": verdict("probe"),
        } | by_kind
        self.sent: list[dict[str, AiRequest]] = []
        self.fails: Exception | None = None

    async def send(self, requests: dict[str, AiRequest]) -> str:
        self.sent.append(requests)
        if self.fails:
            raise self.fails
        return f"batch_{len(self.sent)}"

    async def replies(self, batch_id: str) -> dict[str, AiReply | str] | None:
        if self.polls:
            self.polls -= 1
            return None
        requests = self.sent[int(batch_id.removeprefix("batch_")) - 1]
        kinds = {text: kind for kind, (text, _) in ANSWERS.items()}
        return {key: self.by_kind[kinds[answer_in(r)]] for key, r in requests.items()}


def answer_in(request: AiRequest) -> str:
    text = request.messages[0]["content"][0]["text"]
    return text.split("<answer>\n")[1].split("\n</answer>")[0]


async def run(folder: Path, batches: ScriptedBatches, *arguments: str) -> None:
    await command.main(list(arguments), batches, FixedClock(), folder, poll_seconds=0)


def calls(folder: Path, name: str = "2026-01-01-1") -> list[dict[str, Any]]:
    lines = (folder / "runs" / name / "calls.gen.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def report(folder: Path, name: str = "2026-01-01-1") -> str:
    return (folder / "runs" / name / "report.gen.md").read_text(encoding="utf-8")


async def test_each_answer_goes_out_as_the_servers_own_judge_request(folder: Path) -> None:
    batches = ScriptedBatches()
    await run(folder, batches, "run", "--ceiling", "1")

    [sent] = batches.sent
    assert list(sent.values()) == [
        judge.request(
            judge.AnswerToJudge(
                concept="Osmosis",
                passage="[page 2]\nText 2.\n\n[page 3]\nText 3.",
                question="Which way does the water move?",
                criterion="Water moves to the salty side.",
                answer=text,
                try_number=1,
            )
        )
        for text, _ in ANSWERS.values()
    ]


async def test_the_report_counts_a_wrong_move_on_and_a_wrong_denial_against_their_lines(
    folder: Path,
) -> None:
    denied = verdict("probe", "It did not name the salt.")
    batches = ScriptedBatches(polls=2, full=denied, flawed=verdict("move_on"))
    await run(folder, batches, "run", "--ceiling", "1")

    text = report(folder)
    assert "| full | 1 | 1 | 0 | **fail** |" in text
    assert "| flawed | 1 | 1 | 0 | **fail** |" in text
    assert "| side_error | 1 | 0 | 0 | pass |" in text
    assert "It did not name the salt." in text
    assert "Water moves to the salty side." in text


async def test_a_probe_in_place_of_a_reteach_is_reported_and_fails_no_line(folder: Path) -> None:
    await run(folder, ScriptedBatches(flawed=verdict("probe")), "run", "--ceiling", "1")

    text = report(folder)
    assert "| flawed | 1 | 0 | 0 | pass |" in text
    assert "| flawed | 1 of 1 |" in text


async def test_a_call_with_no_verdict_is_not_a_wrong_verdict(folder: Path) -> None:
    batches = ScriptedBatches(
        full=ai_reply("", stop_reason="refusal", refusal_category="bio"), flawed="expired"
    )
    await run(folder, batches, "run", "--ceiling", "1")

    text = report(folder)
    assert "| full | 0 | 0 | 0 | no verdict |" in text
    assert "cells-C1-1_full: refused (bio)" in text
    assert "cells-C1-1_flawed: expired" in text


async def test_every_paid_call_has_a_line_with_its_cost_in_a_batch(folder: Path) -> None:
    refused = ai_reply(
        "",
        stop_reason="refusal",
        refusal_category="bio",
        attempts=[Attempt("claude-sonnet-5-5", 2000, 0, 0, 0)],
    )
    await run(folder, ScriptedBatches(full=refused, flawed="expired"), "run", "--ceiling", "1")

    lines = {line["kind"]: line for line in calls(folder)}
    assert {kind: Decimal(line["cost"]) for kind, line in lines.items()} == {
        "full": Decimal("0.002"),
        "flawed": Decimal(0),
        "side_error": Decimal("0.0025"),
    }
    assert (lines["full"]["stop_reason"], lines["full"]["refusal_category"]) == ("refusal", "bio")
    assert "$0.0045" in report(folder)


async def test_a_run_over_its_ceiling_sends_nothing(folder: Path) -> None:
    batches = ScriptedBatches()
    with pytest.raises(SystemExit, match="ceiling"):
        await run(folder, batches, "run", "--ceiling", "0.001")

    assert batches.sent == []
    assert not (folder / "runs").exists()


async def test_an_estimate_sends_nothing(folder: Path, capsys: pytest.CaptureFixture[str]) -> None:
    batches = ScriptedBatches()
    await run(folder, batches, "estimate")

    assert batches.sent == []
    assert "3 calls" in capsys.readouterr().out


async def test_a_run_that_stopped_while_it_waited_is_collected_and_not_paid_again(
    folder: Path,
) -> None:
    batches = ScriptedBatches()
    stopped = folder / "runs" / "2026-01-01-1"
    await run(folder, batches, "run", "--ceiling", "1")
    (stopped / "calls.gen.jsonl").unlink()
    (stopped / "report.gen.md").unlink()

    with pytest.raises(SystemExit, match="collect"):
        await run(folder, batches, "run", "--ceiling", "1")
    await run(folder, batches, "collect")

    assert len(batches.sent) == 1
    assert len(calls(folder)) == 3


async def test_a_batch_that_may_have_been_sent_blocks_the_next_run(folder: Path) -> None:
    batches = ScriptedBatches()
    batches.fails = ConnectionError("The connection dropped.")
    with pytest.raises(ConnectionError):
        await run(folder, batches, "run", "--ceiling", "1")
    batches.fails = None

    for arguments in (["run", "--ceiling", "1"], ["collect"]):
        with pytest.raises(SystemExit, match="Console"):
            await run(folder, batches, *arguments)
    assert len(batches.sent) == 1


async def test_repeats_judge_each_answer_again_and_report_the_answers_that_changed(
    folder: Path,
) -> None:
    batches = ScriptedBatches()
    await run(folder, batches, "run", "--ceiling", "1", "--repeats", "2")

    assert len(batches.sent[0]) == 6
    assert "| full | 2 | 0 | 0 | pass |" in report(folder)
    assert "3 of 3 answers got the same verdict in all 2 repeats" in report(folder)


async def test_two_runs_on_one_day_keep_their_own_reports(folder: Path) -> None:
    await run(folder, ScriptedBatches(), "run", "--ceiling", "1")
    await run(folder, ScriptedBatches(), "run", "--ceiling", "1")

    assert len(calls(folder)) == len(calls(folder, "2026-01-01-2")) == 3


def test_the_real_set_is_whole() -> None:
    answers = load(SET_FOLDER)

    assert len({answer.id for answer in answers}) == len(answers) > 300
    assert {answer.kind for answer in answers} == set(LINES)
    for answer in answers:
        # A passage that is only the quote is a sign of a page that is missing.
        assert answer.to_judge.passage.startswith("[page "), answer.id
        right = {"full", "core", "true_in", "true_out"}
        assert ("move_on" in answer.correct) == (answer.kind in right), answer.id
