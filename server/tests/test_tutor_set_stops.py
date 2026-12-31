"""What the tutor's test set pays for again, and which two runs it compares."""

import asyncio
import json
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from suro.outside import BROKEN_OFF, AiRequest
from suro.teaching import handoff
from suro.tutor import tutor
from tests.quiz_support import REFUSED
from tests.support import Scripted, ai_reply
from tests.test_judge_set_stops import turned_down
from tests.tutor_set_support import (
    RUN,
    ScriptedTutor,
    answer,
    calls,
    key,
    make_set,
    report,
    run,
    told,
)

ONE = ["run", "--ceiling", "1", "--repeats", "1"]
OTHER_MODEL = ["--model", "claude-haiku-5-5", "--with", RUN]


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    return make_set(tmp_path)


def change(folder: Path, id_: str, **fields: Any) -> None:
    file = folder / "exported.json"
    moments = json.loads(file.read_text(encoding="utf-8"))
    for one in moments:
        if one["id"] == id_:
            one.update(fields)
    file.write_text(json.dumps(moments), encoding="utf-8")


async def test_a_run_with_other_parts_is_not_compared(folder: Path) -> None:
    await run(folder, ScriptedTutor(), "run", "--ceiling", "1")
    change(folder, "N01", parts=["Water moves.", "It goes to the salty side.", "It is passive."])
    ai = ScriptedTutor()
    with pytest.raises(SystemExit, match=RUN):
        await run(folder, ai, "run", "--ceiling", "1", *OTHER_MODEL)
    assert ai.requests == []


async def test_another_model_is_not_compared_with_a_run_of_other_instructions(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    await run(folder, ScriptedTutor(), "run", "--ceiling", "1")
    monkeypatch.setattr(tutor, "INSTRUCTIONS", tutor.INSTRUCTIONS + "Be kind.\n\n")
    ai = ScriptedTutor()
    with pytest.raises(SystemExit, match=RUN):
        await run(folder, ai, "run", "--ceiling", "1", *OTHER_MODEL)
    assert ai.requests == []


async def test_a_run_on_the_same_model_can_be_compared_after_a_change_of_the_instructions(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    await run(folder, ScriptedTutor(), "run", "--ceiling", "1")
    monkeypatch.setattr(tutor, "INSTRUCTIONS", tutor.INSTRUCTIONS + "Be kind.\n\n")
    ai = ScriptedTutor()
    await run(folder, ai, "run", "--ceiling", "1", "--with", RUN)

    assert len(ai.requests) == 6
    assert len(key(folder, "2026-01-01-2")) == 12


async def test_a_run_is_not_compared_with_one_that_is_not_done(folder: Path) -> None:
    with pytest.raises(SystemExit):
        await run(folder, ScriptedTutor(), "run", "--ceiling", "0.001")
    ai = ScriptedTutor()
    with pytest.raises(SystemExit, match="not done"):
        await run(folder, ai, "run", "--ceiling", "1", *OTHER_MODEL)
    assert ai.requests == []


async def test_a_run_that_is_given_up_after_a_change_keeps_its_paid_replies(folder: Path) -> None:
    ai = ScriptedTutor()
    with pytest.raises(SystemExit, match="reached its ceiling"):
        await run(folder, ai, "run", "--ceiling", "0.01")
    change(folder, "S01", good_reply="Says that salt is a mineral.")
    with pytest.raises(SystemExit, match="delete only the file"):
        await run(folder, ai, "continue", "--ceiling", "1")
    # What the command says to do.
    (folder / "runs" / RUN / "run.json").unlink()
    await run(folder, ai, "run", "--ceiling", "1")

    assert len(ai.requests) == len(calls(folder, "2026-01-01-2")) == 6


async def test_new_calls_that_are_all_turned_down_stop_a_run_that_has_replies_of_an_earlier_one(
    folder: Path,
) -> None:
    await run(folder, ScriptedTutor(), *ONE)
    fault = turned_down(400, "Not valid.")
    ai = ScriptedTutor(S01=fault, S02=fault, N01=fault)
    with pytest.raises(SystemExit, match="3 of 6 calls are left"):
        await run(folder, ai, "run", "--ceiling", "1")


async def test_a_refused_reply_of_an_earlier_run_goes_out_again(folder: Path) -> None:
    first = ScriptedTutor(S01=REFUSED)
    await run(folder, first, *ONE)
    assert len(first.requests) == 3
    # From now on, the tutor would reply.
    found = []
    for name in ("2026-01-01-2", "2026-01-01-3"):
        later = ScriptedTutor()
        await run(folder, later, *ONE)
        await run(folder, later, "grade", str(answer(folder, name)))
        [side] = [call for call in calls(folder, name) if call["id"] == "S01_1"]
        graded = "none: refused" not in report(folder, name)
        found.append((len(later.requests), side["failure"], graded))

    # Run 2 sends the refused call again, and run 3 finds its good reply.
    assert found == [(1, None, True), (0, None, True)]


async def test_the_report_counts_the_unusable_replies_of_earlier_runs_only(folder: Path) -> None:
    no_question = told("Look again.")
    await run(folder, ScriptedTutor(S01=REFUSED, N01=no_question), *ONE)
    await run(folder, ScriptedTutor(N01=no_question), *ONE)
    await run(folder, ScriptedTutor(), *ONE)
    await run(folder, ScriptedTutor(), *ONE)
    found = []
    for number in range(1, 5):
        name = f"2026-01-01-{number}"
        await run(folder, ScriptedTutor(), "grade", str(answer(folder, name)))
        lines = report(folder, name).splitlines()
        found.append([line for line in lines if line.startswith("Earlier calls")])

    start = "Earlier calls of the same requests with no usable reply, which the table leaves out: "
    # Run 4 sends nothing, because it finds the good replies of the runs before it.
    assert found == [
        [],
        [f"{start}2 (N01_1, S01_1)."],
        [f"{start}3 (N01_1, S01_1)."],
        [f"{start}3 (N01_1, S01_1)."],
    ]


async def test_a_broken_off_reply_keeps_its_cost_and_goes_out_again_in_a_new_run(
    folder: Path,
) -> None:
    broken = ai_reply("{", stop_reason=BROKEN_OFF)
    await run(folder, ScriptedTutor(S01=broken), *ONE)
    ai = ScriptedTutor()
    await run(folder, ai, *ONE)

    line = calls(folder)[0]
    # 1,000 input tokens and 1,000 output tokens.
    assert (line["failure"], line["stop_reason"], line["cost"]) == ("broken", BROKEN_OFF, "0.012")
    assert len(ai.requests) == 1


async def test_a_change_of_the_handoff_sends_a_moment_after_a_pause_again(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    opening = {"place": "You taught it.", "records": "- None.", "messages": "{}"}
    change(folder, "S01", opening=opening)
    await run(folder, ScriptedTutor(), *ONE)
    monkeypatch.setattr("tutor_set.moments.HANDOFF", handoff.HANDOFF + " Be kind.")
    ai = ScriptedTutor()
    await run(folder, ai, *ONE)

    assert len(ai.requests) == 1
    ending = ai.requests[0].messages[0]["content"][2]["text"]
    assert ending.endswith(" Be kind.")
    assert "You taught it." in ending


async def test_the_calls_with_the_same_first_message_never_run_at_the_same_time(
    folder: Path,
) -> None:
    class Watched(ScriptedTutor):
        async def next_reply(self, request: AiRequest) -> Scripted:
            index = request.messages[0]["content"][1]["text"]
            running.append(index)
            moments.append(Counter(running))
            await asyncio.sleep(0.001)
            running.remove(index)
            return await super().next_reply(request)

    running: list[str] = []
    moments: list[Counter[str]] = []
    change(folder, "N01", index="Another index.")
    await run(folder, Watched(), "run", "--ceiling", "1")

    assert all(max(moment.values()) == 1 for moment in moments)
    # The calls with another first message do.
    assert max(len(moment) for moment in moments) == 2


async def test_the_replies_to_a_moment_are_in_a_random_order_in_the_text(folder: Path) -> None:
    await run(folder, ScriptedTutor(), "run", "--ceiling", "1", "--repeats", "5")

    order = [call for _, call in key(folder).values()]
    assert sorted(order) == sorted(call["id"] for call in calls(folder))
    # By chance, all three moments are in order in about 1 of 2 million runs.
    assert order != [call["id"] for call in calls(folder)]


async def test_a_reply_with_no_message_is_no_usable_reply(folder: Path) -> None:
    await run(folder, ScriptedTutor(S01=told(" ")), *ONE)

    assert calls(folder)[0]["failure"] == "broken"
    assert "S01_1" not in [call for _, call in key(folder).values()]


async def test_two_moments_with_one_id_send_nothing(folder: Path) -> None:
    change(folder, "S02", id="S01")
    ai = ScriptedTutor()
    with pytest.raises(SystemExit, match="More than one moment has the ID S01"):
        await run(folder, ai, "run", "--ceiling", "1")

    assert ai.requests == []
