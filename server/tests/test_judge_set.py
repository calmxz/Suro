"""The command that runs the test set of the judge, with a scripted AI."""

import json
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest

from judge_set.answers import SET_FOLDER
from suro.judge import judge
from suro.outside import BROKEN_OFF, AiReply, Attempt
from tests.judge_set_support import ANSWERS, ScriptedJudge, calls, make_set, report, run, verdict
from tests.quiz_support import REFUSED, judge_message
from tests.support import ai_reply


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    return make_set(tmp_path)


async def test_each_answer_goes_out_as_the_servers_own_judge_request_with_no_fallback(
    folder: Path,
) -> None:
    ai = ScriptedJudge()
    await run(folder, ai, "run", "--ceiling", "1")

    assert ai.requests == [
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
            fallback=False,
        )
        for text, _ in ANSWERS.values()
    ]


async def test_an_answer_to_a_second_try_goes_out_as_try_2(folder: Path) -> None:
    file = folder / "questions" / "cells-C1-1.json"
    question = json.loads(file.read_text(encoding="utf-8"))
    file.write_text(json.dumps(question | {"try_number": 2}), encoding="utf-8")
    ai = ScriptedJudge()
    await run(folder, ai, "run", "--ceiling", "1")

    assert len(ai.requests) == 3
    for request in ai.requests:
        assert "This is try 2 of 3 on this concept." in judge_message(request)


async def test_the_report_shows_a_wrong_move_on_and_a_wrong_denial(
    folder: Path,
) -> None:
    denied = verdict("probe", "It did not name the salt.")
    ai = ScriptedJudge(full=denied, flawed=verdict("move_on"))
    await run(folder, ai, "run", "--ceiling", "1")

    text = report(folder)
    assert "| full | 1 | 0 | 1 | 0 | **fail** |" in text
    assert "| flawed | 1 | 0 | 1 | 0 | **fail** |" in text
    assert "| side_error | 1 | 0 | 0 | 0 | pass |" in text
    assert "It did not name the salt." in text
    assert "Water moves to the salty side." in text


async def test_a_probe_in_place_of_a_reteach_is_reported_and_fails_no_line(folder: Path) -> None:
    await run(folder, ScriptedJudge(flawed=verdict("probe")), "run", "--ceiling", "1")

    text = report(folder)
    assert "| flawed | 1 | 0 | 0 | 0 | pass |" in text
    assert "| flawed | 1 of 1 |" in text


async def test_a_call_with_no_verdict_is_not_a_wrong_verdict(folder: Path) -> None:
    ai = ScriptedJudge(full=REFUSED, flawed=ai_reply("{", stop_reason=BROKEN_OFF))
    await run(folder, ai, "run", "--ceiling", "1")

    text = report(folder)
    assert "| full | 1 | 1 | 0 | 0 | not enough verdicts |" in text
    assert "cells-C1-1_full, repeat 1: refused (bio)" in text
    assert "cells-C1-1_flawed, repeat 1: broken" in text


async def test_every_paid_call_has_a_line_with_its_full_cost(folder: Path) -> None:
    refused = ai_reply(
        "",
        stop_reason="refusal",
        refusal_category="bio",
        attempts=[Attempt("claude-sonnet-5-5", 2000, 0, 0, 0)],
    )
    await run(folder, ScriptedJudge(full=refused), "run", "--ceiling", "1")

    lines = {line["kind"]: line for line in calls(folder)}
    assert {kind: Decimal(line["cost"]) for kind, line in lines.items()} == {
        "full": Decimal("0.004"),
        "flawed": Decimal("0.005"),
        "side_error": Decimal("0.005"),
    }
    assert (lines["full"]["stop_reason"], lines["full"]["refusal_category"]) == ("refusal", "bio")
    assert "$0.0140" in report(folder)


async def test_the_line_of_a_call_has_its_thinking_tokens_or_none_when_they_are_unknown(
    folder: Path,
) -> None:
    ai = ScriptedJudge(full=replace(verdict("move_on"), thinking_tokens=40))
    await run(folder, ai, "run", "--ceiling", "1")

    lines = {line["kind"]: line["thinking_tokens"] for line in calls(folder)}
    assert (lines["full"], lines["flawed"]) == (40, None)


async def test_repeats_judge_each_answer_again_and_count_the_answers_that_did_not_change(
    folder: Path,
) -> None:
    ai = ScriptedJudge(full=[verdict("move_on"), verdict("probe")])
    await run(folder, ai, "run", "--ceiling", "1", "--repeats", "2")

    assert len(ai.requests) == 6
    assert "| full | 2 | 0 | 1 | 0 | **fail** |" in report(folder)
    assert "2 of 3 answers got the same verdict in all 2 repeats" in report(folder)
    assert "### cells-C1-1_full, repeat 2: probe" in report(folder)


@pytest.mark.parametrize("setting, value", [("EFFORT", "max"), ("MODEL", "claude-opus-5-5")])
async def test_the_estimate_of_a_judge_that_was_not_measured_needs_the_output_tokens_to_expect(
    folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    setting: str,
    value: str,
) -> None:
    monkeypatch.setattr(judge, setting, value)
    ai = ScriptedJudge()
    with pytest.raises(SystemExit, match="--output-tokens"):
        await run(folder, ai, "estimate")
    await run(folder, ai, "estimate", "--output-tokens", "1000")

    assert "Likely cost: $" in capsys.readouterr().out
    assert ai.requests == []


async def test_a_run_can_test_another_model_and_effort_level(folder: Path) -> None:
    ai = ScriptedJudge()
    other = ["--model", "claude-haiku-5-5", "--effort", "medium"]
    await run(folder, ai, "run", "--ceiling", "1", *other)

    assert {(r.model, r.effort) for r in ai.requests} == {("claude-haiku-5-5", "medium")}
    assert "claude-haiku-5-5 at medium effort" in report(folder)


async def test_a_model_with_no_price_sends_nothing(
    folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ai = ScriptedJudge()
    arguments = ["--ceiling", "1", "--model", "claude-new"]
    with pytest.raises(SystemExit):
        await run(folder, ai, "run", *arguments)

    assert "invalid choice: 'claude-new'" in capsys.readouterr().err
    assert ai.requests == []


async def test_the_runs_are_compared_by_their_wrong_verdicts_and_the_cost_of_a_direct_call(
    folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    await run(folder, ScriptedJudge(full=verdict("probe")), "run", "--ceiling", "1")
    cached = [Attempt("claude-sonnet-5-5", 500, 100, 500, 9500)]
    probe = replace(verdict("probe"), attempts=cached)
    free = replace(REFUSED, attempts=[])
    other = ScriptedJudge(full=free, flawed=verdict("move_on"), side_error=probe)
    await run(folder, other, "run", "--ceiling", "1", "--effort", "low")
    # This run has no report.
    with pytest.raises(SystemExit):
        await run(folder, other, "run", "--ceiling", "0.001")
    capsys.readouterr()
    await run(folder, other, "compare")

    # A verdict with no cached tokens costs $0.005 as a direct call. The refusal cost
    # nothing, and it does not make a verdict cheaper. The probe with 10,000 cached tokens costs
    # $0.003: each of them counts as a cache read, also those that this run wrote.
    model = "claude-sonnet-5-6"
    assert capsys.readouterr().out.splitlines()[2:] == [
        f"| 2026-01-01-1 | {model} | medium | 0 of 2 | 1 of 1 | 0 | full | $5.00 |",
        f"| 2026-01-01-2 | {model} | low | 1 of 2 | 0 of 1 | 1 | full, flawed | $4.00 |",
    ]


async def test_the_estimate_shows_the_likely_cost_and_the_worst_cost(
    folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # 3 million characters are a million tokens: $2.50 to store them, and $0.10 to find them.
    (folder / "pages" / "cells" / "2.txt").write_text("a" * 3_000_000)
    ai = ScriptedJudge()
    await run(folder, ai, "estimate")

    out = capsys.readouterr().out
    # The rest of the three calls costs about $0.01 to $0.03.
    assert "3 calls" in out
    assert "Likely cost: $2.71. The first call on the same pages stores them" in out
    assert "Worst cost: $7.53. No call finds stored text." in out
    assert ai.requests == []


async def test_the_likely_cost_of_the_set_fits_the_tokens_of_its_last_runs(
    capsys: pytest.CaptureFixture[str],
) -> None:
    await run(SET_FOLDER, ScriptedJudge(), "estimate")

    likely = float(capsys.readouterr().out.split("Likely cost: $")[1].split(". ")[0])
    # The runs of 2026-12-28 cost $1.44 at the price of direct calls. More of their calls found the
    # stored text than the estimate expects.
    assert 1.44 < likely < 1.80


@pytest.mark.parametrize("ceiling", ["$3", "NaN", "Infinity", "0"])
async def test_a_ceiling_that_is_no_amount_sends_nothing(folder: Path, ceiling: str) -> None:
    ai = ScriptedJudge()
    with pytest.raises(SystemExit):
        await run(folder, ai, "run", "--ceiling", ceiling)

    assert ai.requests == []


async def test_a_run_that_cost_more_than_its_ceiling_says_so(folder: Path) -> None:
    dear = replace(verdict("move_on"), attempts=[Attempt("claude-sonnet-5-5", 0, 1_000_000, 0, 0)])
    await run(folder, ScriptedJudge(side_error=dear), "run", "--ceiling", "1")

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
    await run(folder, ScriptedJudge(full=reply), "run", "--ceiling", "1")

    [line] = [line for line in calls(folder) if line["kind"] == "full"]
    # 1,000 input tokens and 1,000 output tokens, at the price of a direct call.
    assert (line["failure"], Decimal(line["cost"])) == (failure, Decimal("0.012"))


async def test_text_of_the_judge_stays_in_its_line(folder: Path) -> None:
    reason = "One.\n## Two\u2028Three\x9b"
    await run(folder, ScriptedJudge(full=verdict("probe", reason)), "run", "--ceiling", "1")

    assert "- **The judge's reason:** One. ## Two Three\n" in report(folder)
    assert (folder / "runs" / "2026-01-01-1" / "calls.gen.jsonl").read_bytes().isascii()
    assert calls(folder)[0]["reason"] == reason


async def test_two_runs_on_one_day_keep_their_own_reports(folder: Path) -> None:
    await run(folder, ScriptedJudge(), "run", "--ceiling", "1")
    await run(folder, ScriptedJudge(), "run", "--ceiling", "1")

    assert len(calls(folder)) == len(calls(folder, "2026-01-01-2")) == 3
