from decimal import Decimal

import httpx
from sqlalchemy import delete

from suro.database import Database
from suro.doubt.doubt_report import Mark, MaterialDoubts, ObjectiveDoubts, doubts, lines
from suro.models import LedgerLine
from suro.outside import BROKEN_OFF, AiReply, Attempt
from tests.objective_support import know, quizzed_known, take_quiz
from tests.review_support import id_of, in_review, material, order
from tests.support import ScriptedAi, ai_reply, check_reply
from tests.teaching_support import rated, ready_material, said, send, start_ended


async def taught(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    check: AiReply | BaseException,
    *marks: tuple[int, str],
) -> int:
    """A material whose teaching started after this check, and whose tutor marked these."""
    ai.scripts["doubt_check"] = [check]
    ai.scripts["tutor"] = [said(doubts=marks[:1])]
    ai.scripts["tutor_rating"] = rated("weak")
    ai.scripts["tutor_move"] = [said("Next.", doubts=marks[1:])]
    material_id = await ready_material(client, ai)
    await start_ended(client, material_id)
    await send(client, material_id, "Energy.")
    return material_id


async def test_the_report_counts_each_distinct_mark_and_lists_the_marks_the_check_did_not_name(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    check = check_reply((2, "Cells make energy from food."), (3, "Fire is cold."))
    await taught(
        client,
        ai,
        check,
        # Part of a doubt of the check, in another case and with other punctuation.
        (2, "cells make ENERGY"),
        (2, "Cells, make energy!"),
        (3, "Water boils at 50 C."),
        # The words of a doubt of the check, on another page.
        (3, "Cells make energy from food."),
        # No words at all.
        (2, "..."),
    )

    [found] = await doubts(empty_database)

    [objective] = found.objectives
    assert objective.title == "Objective O1"
    assert len(objective.tutor_marks) == 4
    assert objective.not_named == [
        Mark(3, "Water boils at 50 C."),
        Mark(3, "Cells make energy from food."),
        Mark(2, "..."),
    ]


async def test_the_report_counts_each_distinct_doubt_of_the_check_once(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    check = check_reply(
        (2, "Cells make ice."), (2, "cells, make ICE"), (3, "Cells make ice."), (3, "Hot.")
    )
    await taught(client, ai, check)

    [found] = await doubts(empty_database)

    [objective] = found.objectives
    assert objective.check_doubts == [
        Mark(2, "Cells make ice."),
        Mark(3, "Cells make ice."),
        Mark(3, "Hot."),
    ]


async def test_the_report_counts_a_mark_on_a_page_that_the_check_did_not_read_apart(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    # Page 5 is of a concept that the objective builds on, so the check does not read it.
    await taught(client, ai, check_reply(), (5, "Built on."), (2, "Own."))

    [found] = await doubts(empty_database)

    [objective] = found.objectives
    assert objective.not_read == [Mark(5, "Built on.")]
    assert objective.not_named == [Mark(2, "Own.")]
    assert len(objective.tutor_marks) == 2


async def test_with_no_done_check_the_report_counts_no_mark_as_not_named(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    await taught(client, ai, ai_reply("", stop_reason="refusal"), (2, "Own."))
    await taught(client, ai, ConnectionError("The network is down."), (2, "Own."))

    report = await doubts(empty_database)

    assert [m.objectives[0].not_named for m in report] == [None, None]
    printed = lines(report)
    assert (
        "    doubts of the check: 0, marks of the tutor: 1, marks on pages that the check did not "
        "read: 0, marks that the check did not name: not available, the check is refused" in printed
    )
    assert not [line for line in printed if "Not named by the check" in line]


def test_the_totals_leave_out_an_objective_with_no_done_check() -> None:
    done = ObjectiveDoubts("Done", "done", [], [Mark(2, "A.")], [], [Mark(2, "A.")])
    refused = ObjectiveDoubts("Refused", "refused", [], [Mark(2, "B.")], [], None)

    printed = lines([MaterialDoubts(1, [done, refused], Decimal(0))])

    assert (
        "  Totals: doubts of the check: 0, marks of the tutor: 2, marks on pages that the check "
        "did not read: 0, marks that the check did not name: 1, objectives without a done check: 1"
        in printed
    )
    assert (
        "  Totals: doubts of the check: 0, marks of the tutor: 1, marks on pages that the check "
        "did not read: 0, marks that the check did not name: not available, no check is done"
        in lines([MaterialDoubts(1, [refused], Decimal(0))])
    )


def test_a_control_character_in_a_title_or_a_statement_stays_inside_its_quotes() -> None:
    def report(title: str, statement: str) -> list[str]:
        objective = ObjectiveDoubts(title, "done", [], [], [], [Mark(2, statement)])
        return lines([MaterialDoubts(1, [objective], Decimal(0))])

    forged = "A.\n  Totals: forged\x1b[2K\x9b2K\x7f\u2028"
    clean = report("Énergie", "Cells make energy.")
    printed = report(forged, forged)

    assert '  Objective "Énergie": check done' in clean
    assert len(printed) == len(clean)
    assert [line for line in printed if line.startswith("  Totals:")] == [clean[-2]]
    for line in printed:
        assert line.isprintable()


async def test_the_report_gives_the_state_of_each_check_and_skips_a_material_not_taught(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    done = await taught(client, ai, check_reply())
    refused = await taught(client, ai, ai_reply("", stop_reason="refusal"))
    raised = await taught(client, ai, ConnectionError("The network is down."))
    broke_off = await taught(client, ai, ai_reply("", stop_reason=BROKEN_OFF))
    # A conversation from before the check has no ledger line of a check.
    not_run = await taught(client, ai, ConnectionError("The network is down."))
    async with empty_database.transaction() as db:
        await db.execute(delete(LedgerLine).where(LedgerLine.material_id == not_run))
    await ready_material(client, ai)

    report = await doubts(empty_database)

    assert [(m.material_id, m.objectives[0].check) for m in report] == [
        (done, "done"),
        (refused, "refused"),
        (raised, "failed (suro:no_reply)"),
        (broke_off, "failed (suro:broken_off)"),
        (not_run, "not run"),
    ]


async def test_the_report_gives_the_cost_of_the_check_for_each_material(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    # 1,000 input tokens at $2 and 1,000 output tokens at $10 for a million.
    await taught(client, ai, check_reply())
    expensive = ai_reply(
        "", stop_reason="refusal", attempts=[Attempt("claude-sonnet-5-5", 2_000_000, 0, 0, 0)]
    )
    await taught(client, ai, expensive)

    report = await doubts(empty_database)

    assert [m.check_cost for m in report] == [Decimal("0.012"), Decimal(4)]
    assert "  Cost of the check: $4.0000" in lines(report)


async def test_the_report_prints_the_totals_of_each_material(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    await taught(
        client,
        ai,
        check_reply((2, "Cells make ice.")),
        (2, "Cells make ice"),
        (3, "Hot."),
        (5, "Built on."),
    )

    printed = lines(await doubts(empty_database))

    assert printed[0].startswith("Material ")
    assert '  Objective "Objective O1": check done' in printed
    assert (
        "  Totals: doubts of the check: 1, marks of the tutor: 3, marks on pages that the check "
        "did not read: 1, marks that the check did not name: 1" in printed
    )
    assert '    Not named by the check: page 3: "Hot."' in printed


async def test_a_failed_check_counts_for_its_own_objective_only(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.scripts["doubt_check"] = [
        ConnectionError("The network is down."),
        ai_reply("", stop_reason=BROKEN_OFF),
        ConnectionError("The network is down."),
    ]
    material_id = await quizzed_known(client, ai)
    for title in ("O2", "O3"):
        await know(client, material_id, title)
        await take_quiz(client, material_id)
    third = id_of(await material(client, material_id), "O3")
    async with empty_database.transaction() as db:
        await db.execute(delete(LedgerLine).where(LedgerLine.objective_id == third))

    [report] = await doubts(empty_database)

    assert [o.check for o in report.objectives] == [
        "failed (suro:no_reply)",
        "failed (suro:broken_off)",
        "not run",
    ]


async def test_an_objective_with_two_conversations_counts_once(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.scripts["tutor"] = [
        ai_reply("", stop_reason=BROKEN_OFF),
        ai_reply("", stop_reason=BROKEN_OFF),
        said(),
    ]
    material_id = await in_review(client, ai)
    # Each start on another objective than the one before it opens a new conversation.
    await start_ended(client, material_id)
    await order(client, material_id, "O3", "O1", "O2")
    await start_ended(client, material_id)
    await order(client, material_id, "O1", "O2", "O3")
    await start_ended(client, material_id)

    [found] = await doubts(empty_database)

    assert [o.title for o in found.objectives] == ["Objective O1", "Objective O3"]
