"""The command that runs the test set of the judge, with a scripted batch."""

import json
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from typing import Any, get_args

import pytest

from judge_set import __main__ as command
from judge_set.answers import SET_FOLDER, load
from judge_set.report import LINES
from judge_set.report import report as make_report
from suro import judge
from suro.outside import AiReply, AiRequest, Attempt, NotSent
from tests.quiz_support import REFUSED, judge_message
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
    """Gives each kind of answer its scripted reply, or one for each repeat.

    It is in progress for `polls` looks.
    """

    def __init__(self, polls: int = 0, **by_kind: AiReply | str | list[AiReply]) -> None:
        self.polls = polls
        self.by_kind: dict[str, AiReply | str | list[AiReply]] = {
            "full": verdict("move_on"),
            "flawed": verdict("reteach"),
            "side_error": verdict("probe"),
        } | by_kind
        self.sent: list[dict[str, AiRequest]] = []
        # The exceptions of the next send, and of the next look at the batch.
        self.fails: Exception | None = None
        self.breaks: Exception | None = None

    async def send(self, requests: dict[str, AiRequest]) -> str:
        self.sent.append(requests)
        if self.fails:
            raise self.fails
        return f"batch_{len(self.sent)}"

    async def replies(self, batch_id: str) -> dict[str, AiReply | str] | None:
        if self.breaks:
            raise self.breaks
        if self.polls:
            self.polls -= 1
            return None
        requests = self.sent[int(batch_id.removeprefix("batch_")) - 1]
        kinds = {text: kind for kind, (text, _) in ANSWERS.items()}
        replies: dict[str, AiReply | str] = {}
        for key, request in requests.items():
            reply = self.by_kind[kinds[answer_in(request)]]
            replies[key] = reply[int(key[-1]) - 1] if isinstance(reply, list) else reply
        return replies


def answer_in(request: AiRequest) -> str:
    return judge_message(request).split("<answer>\n")[1].split("\n</answer>")[0]


async def run(folder: Path, batches: ScriptedBatches, *arguments: str) -> None:
    await command.main(list(arguments), batches, FixedClock(), folder, poll_seconds=0)


def calls(folder: Path, name: str = "2026-01-01-1") -> list[dict[str, Any]]:
    lines = (folder / "runs" / name / "calls.gen.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def report(folder: Path, name: str = "2026-01-01-1") -> str:
    return (folder / "runs" / name / "report.gen.md").read_text(encoding="utf-8")


async def test_each_answer_goes_out_as_the_servers_own_judge_request_with_a_cached_system_text(
    folder: Path,
) -> None:
    batches = ScriptedBatches()
    await run(folder, batches, "run", "--ceiling", "1")

    [sent] = batches.sent
    assert list(sent.values()) == [
        replace(
            judge.request(
                judge.AnswerToJudge(
                    concept="Osmosis",
                    passage="[page 2]\nText 2.\n\n[page 3]\nText 3.",
                    question="Which way does the water move?",
                    criterion="Water moves to the salty side.",
                    answer=text,
                    try_number=1,
                )
            ),
            cache_system=True,
        )
        for text, _ in ANSWERS.values()
    ]


async def test_the_report_shows_a_wrong_move_on_and_a_wrong_denial(
    folder: Path,
) -> None:
    denied = verdict("probe", "It did not name the salt.")
    batches = ScriptedBatches(polls=2, full=denied, flawed=verdict("move_on"))
    await run(folder, batches, "run", "--ceiling", "1")

    text = report(folder)
    assert "| full | 1 | 0 | 1 | 0 | **fail** |" in text
    assert "| flawed | 1 | 0 | 1 | 0 | **fail** |" in text
    assert "| side_error | 1 | 0 | 0 | 0 | pass |" in text
    assert "It did not name the salt." in text
    assert "Water moves to the salty side." in text


async def test_a_probe_in_place_of_a_reteach_is_reported_and_fails_no_line(folder: Path) -> None:
    await run(folder, ScriptedBatches(flawed=verdict("probe")), "run", "--ceiling", "1")

    text = report(folder)
    assert "| flawed | 1 | 0 | 0 | 0 | pass |" in text
    assert "| flawed | 1 of 1 |" in text


async def test_a_call_with_no_verdict_is_not_a_wrong_verdict(folder: Path) -> None:
    batches = ScriptedBatches(full=REFUSED, flawed="expired")
    await run(folder, batches, "run", "--ceiling", "1")

    text = report(folder)
    assert "| full | 1 | 1 | 0 | 0 | not enough verdicts |" in text
    assert "cells-C1-1_full, repeat 1: refused (bio)" in text
    assert "cells-C1-1_flawed, repeat 1: expired" in text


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
    batches.breaks = ConnectionError("The connection dropped.")
    with pytest.raises(ConnectionError):
        await run(folder, batches, "run", "--ceiling", "1")
    batches.breaks = None

    with pytest.raises(SystemExit, match="collect"):
        await run(folder, batches, "run", "--ceiling", "1")
    await run(folder, batches, "collect")

    assert len(batches.sent) == 1
    assert len(calls(folder)) == 3


async def test_a_change_after_the_send_does_not_change_the_report(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    batches = ScriptedBatches(full=verdict("probe"))
    batches.breaks = ConnectionError("The connection dropped.")
    with pytest.raises(ConnectionError):
        await run(folder, batches, "run", "--ceiling", "1")
    batches.breaks = None
    monkeypatch.setattr(judge, "EFFORT", "low")
    question = folder / "questions" / "cells-C1-1.json"
    edited = json.loads(question.read_text(encoding="utf-8"))
    edited["answers"] = [{"kind": "full", "answer": "Edited.", "correct": ["probe"]}]
    question.write_text(json.dumps(edited), encoding="utf-8")
    await run(folder, batches, "collect")

    assert {line["effort"] for line in calls(folder)} == {"medium"}
    assert "3 calls" in report(folder) and "$0.0075" in report(folder)
    assert "Water moves to the salty side." in report(folder)
    assert "Edited." not in report(folder)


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


async def test_the_batch_of_another_run_does_not_finish_a_run(folder: Path) -> None:
    batches = ScriptedBatches()
    await run(folder, batches, "run", "--ceiling", "1")
    batches.fails = ConnectionError("The connection dropped.")
    with pytest.raises(ConnectionError):
        await run(folder, batches, "run", "--ceiling", "1")
    claim = folder / "runs" / "2026-01-01-2" / "batch.json"
    lost = json.loads(claim.read_text(encoding="utf-8"))

    claim.write_text(json.dumps(lost | {"batch_id": "batch_1"}), encoding="utf-8")
    with pytest.raises(SystemExit, match="another run"):
        await run(folder, batches, "collect")
    claim.write_text(json.dumps(lost | {"batch_id": "batch_2"}), encoding="utf-8")
    await run(folder, batches, "collect")

    assert len(calls(folder, "2026-01-01-2")) == 3


async def test_a_batch_that_was_surely_not_sent_leaves_no_run(folder: Path) -> None:
    batches = ScriptedBatches()
    batches.fails = NotSent("ANTHROPIC_API_KEY is not set.")
    with pytest.raises(SystemExit, match="ANTHROPIC_API_KEY"):
        await run(folder, batches, "run", "--ceiling", "1")
    batches.fails = None

    await run(folder, batches, "run", "--ceiling", "1")
    assert len(calls(folder)) == 3


async def test_repeats_judge_each_answer_again_and_count_the_answers_that_did_not_change(
    folder: Path,
) -> None:
    batches = ScriptedBatches(full=[verdict("move_on"), verdict("probe")])
    await run(folder, batches, "run", "--ceiling", "1", "--repeats", "2")

    assert len(batches.sent[0]) == 6
    assert "| full | 2 | 0 | 1 | 0 | **fail** |" in report(folder)
    assert "2 of 3 answers got the same verdict in all 2 repeats" in report(folder)
    assert "### cells-C1-1_full, repeat 2: probe" in report(folder)


async def test_the_ceiling_counts_every_repeat(folder: Path) -> None:
    one = command.estimate(command.requests_of(load(folder), 1))
    batches = ScriptedBatches()
    with pytest.raises(SystemExit, match="ceiling"):
        await run(folder, batches, "run", "--ceiling", str(one * 2), "--repeats", "3")

    assert batches.sent == []


@pytest.mark.parametrize("setting, value", [("EFFORT", "max"), ("MODEL", "claude-opus-5-5")])
async def test_a_judge_that_was_not_measured_needs_the_output_tokens_to_expect(
    folder: Path, monkeypatch: pytest.MonkeyPatch, setting: str, value: str
) -> None:
    monkeypatch.setattr(judge, setting, value)
    batches = ScriptedBatches()
    for arguments in (["estimate"], ["run", "--ceiling", "1"]):
        with pytest.raises(SystemExit, match="--output-tokens"):
            await run(folder, batches, *arguments)
    with pytest.raises(SystemExit, match="ceiling"):
        await run(folder, batches, "run", "--ceiling", "1", "--output-tokens", "100000")
    assert batches.sent == []

    await run(folder, batches, "run", "--ceiling", "1", "--output-tokens", "1000")
    assert len(batches.sent) == 1


async def test_a_run_can_test_another_model_and_effort_level(folder: Path) -> None:
    other = ["--model", "claude-haiku-5-5", "--effort", "medium"]
    batches = ScriptedBatches()
    with pytest.raises(SystemExit, match="--output-tokens"):
        await run(folder, batches, "run", "--ceiling", "1", *other)
    await run(folder, batches, "run", "--ceiling", "1", *other, "--output-tokens", "1000")

    [sent] = batches.sent
    assert {(r.model, r.effort) for r in sent.values()} == {("claude-haiku-5-5", "medium")}
    assert "claude-haiku-5-5 at medium effort" in report(folder)


async def test_a_model_with_no_price_sends_nothing(
    folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    batches = ScriptedBatches()
    arguments = ["--ceiling", "1", "--model", "claude-new", "--output-tokens", "1000"]
    with pytest.raises(SystemExit):
        await run(folder, batches, "run", *arguments)

    assert "invalid choice: 'claude-new'" in capsys.readouterr().err
    assert batches.sent == []


async def test_the_runs_are_compared_by_their_wrong_verdicts_and_the_cost_of_a_direct_call(
    folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    await run(folder, ScriptedBatches(full=verdict("probe")), "run", "--ceiling", "1")
    cached = [Attempt("claude-sonnet-5-5", 500, 100, 500, 1000)]
    probe = replace(verdict("probe"), attempts=cached)
    other = ScriptedBatches(full="expired", flawed=verdict("move_on"), side_error=probe)
    low = ["--effort", "low", "--output-tokens", "100"]
    await run(folder, other, "run", "--ceiling", "1", *low)
    other.breaks = ConnectionError("This run has no report yet.")
    with pytest.raises(ConnectionError):
        await run(folder, other, "run", "--ceiling", "1")
    capsys.readouterr()
    await run(folder, other, "compare")

    # Each verdict costs $0.005 as a direct call. The item with no reply cost nothing, and it does
    # not make a verdict cheaper. The cache is left out, because its hits depend on luck.
    model = "claude-sonnet-5-6"
    assert capsys.readouterr().out.splitlines()[2:] == [
        f"| 2026-01-01-1 | {model} | medium | 0 of 2 | 1 of 1 | 0 | full | $5.00 |",
        f"| 2026-01-01-2 | {model} | low | 1 of 2 | 0 of 1 | 1 | full, flawed | $5.00 |",
    ]


def test_the_estimate_expects_no_help_from_the_cache() -> None:
    [request, *_] = command.requests_of(load(SET_FOLDER), 1).values()
    # A million tokens at 3 characters for each. A cache write of them costs $2.50, and half in a
    # batch.
    long = replace(request, system="a" * 3_000_000)

    assert command.estimate({"a": long}) > Decimal("1.25")


def test_the_estimate_of_the_set_is_above_the_cost_of_real_calls() -> None:
    requests = command.requests_of(load(SET_FOLDER), 1)

    # The run 2026-12-24-5 of this judge: $0.009 for each call with no cache, and a batch costs half.
    assert command.estimate(requests) > len(requests) * Decimal("0.009") / 2


@pytest.mark.parametrize("ceiling", ["$3", "NaN", "Infinity", "0"])
async def test_a_ceiling_that_is_no_amount_sends_nothing(folder: Path, ceiling: str) -> None:
    batches = ScriptedBatches()
    with pytest.raises(SystemExit):
        await run(folder, batches, "run", "--ceiling", ceiling)

    assert batches.sent == []


async def test_a_run_that_cost_more_than_its_ceiling_says_so(folder: Path) -> None:
    dear = replace(verdict("move_on"), attempts=[Attempt("claude-sonnet-5-5", 0, 1_000_000, 0, 0)])
    await run(folder, ScriptedBatches(full=dear), "run", "--ceiling", "1")

    assert "more than its ceiling of $1" in report(folder)


@pytest.mark.parametrize(
    "reply, failure",
    [
        (ai_reply('{"reason": "Your', stop_reason="max_tokens"), "cut_off"),
        (ai_reply("not JSON"), "broken"),
    ],
)
async def test_a_paid_reply_with_no_verdict_keeps_its_cost(
    folder: Path, reply: AiReply, failure: str
) -> None:
    await run(folder, ScriptedBatches(full=reply), "run", "--ceiling", "1")

    [line] = [line for line in calls(folder) if line["kind"] == "full"]
    # 1,000 input tokens and 1,000 output tokens, at half the price.
    assert (line["failure"], Decimal(line["cost"])) == (failure, Decimal("0.006"))


async def test_text_of_the_judge_stays_in_its_line(folder: Path) -> None:
    reason = "One.\n## Two\u2028Three\x9b"
    await run(folder, ScriptedBatches(full=verdict("probe", reason)), "run", "--ceiling", "1")

    assert "- **The judge's reason:** One. ## Two Three\n" in report(folder)
    assert (folder / "runs" / "2026-01-01-1" / "calls.gen.jsonl").read_bytes().isascii()
    assert calls(folder)[0]["reason"] == reason


@pytest.mark.parametrize(
    "kind, count, wrong, missing, result",
    [
        ("full", 42, 2, 0, "pass"),
        ("full", 42, 3, 0, "**fail**"),
        ("flawed", 42, 0, 0, "pass"),
        ("flawed", 42, 1, 0, "**fail**"),
        ("core", 42, 4, 0, "pass"),
        ("core", 42, 5, 0, "**fail**"),
        ("core", 42, 3, 1, "pass"),
        ("core", 42, 0, 41, "not enough verdicts"),
        ("core", 42, 5, 37, "**fail**"),
        ("true_in", 27, 20, 0, "no pass line"),
    ],
)
def test_a_kind_passes_only_when_the_missing_verdicts_cannot_change_it(
    kind: str, count: int, wrong: int, missing: int, result: str
) -> None:
    good = "reteach" if kind == "flawed" else "move_on"
    bad = "move_on" if kind == "flawed" else "probe"
    verdicts = [bad] * wrong + [None] * missing + [good] * (count - wrong - missing)
    found = [
        {
            "id": f"a{n}_1",
            "answer": f"a{n}",
            "repeat": 1,
            "kind": kind,
            "correct": [good],
            "question": "Q?",
            "text": "A.",
            "verdict": value,
            "reason": "R.",
            "failure": None if value else "expired",
            "refusal_category": None,
            "model_asked": "m",
            "effort": "high",
            "cost": "0",
        }
        for n, value in enumerate(verdicts)
    ]

    [row] = [
        x for x in make_report("r", found, Decimal(1)).splitlines() if x.startswith("| " + kind)
    ]
    assert row.endswith(f"| {result} |")


async def test_two_runs_on_one_day_keep_their_own_reports(folder: Path) -> None:
    await run(folder, ScriptedBatches(), "run", "--ceiling", "1")
    await run(folder, ScriptedBatches(), "run", "--ceiling", "1")

    assert len(calls(folder)) == len(calls(folder, "2026-01-01-2")) == 3


def test_the_real_set_is_whole() -> None:
    answers = load(SET_FOLDER)

    assert len({answer.id for answer in answers}) == len(answers) == 351
    assert {answer.kind for answer in answers} == set(LINES)
    for file in (SET_FOLDER / "pages").rglob("*.txt"):
        assert file.read_text(encoding="utf-8").strip(), file
    for answer in answers:
        assert answer.to_judge.passage.startswith("[page "), answer.id
        assert answer.correct and set(answer.correct) <= set(get_args(judge.Verdict)), answer.id
        right = {"full", "core", "true_in", "true_out"}
        assert ("move_on" in answer.correct) == (answer.kind in right), answer.id
