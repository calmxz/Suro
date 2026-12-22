"""The owner's report of the doubted statements: `uv run python -m suro.doubt_report` in server/.

For each material, it gives each objective that has a tutor conversation: the state of its check,
the doubts of the check, and the tutor's marks. Of the tutor's marks, it counts those on pages that
the check does not read, and those on the objective's own pages that the check did not name. Only a
done check gives the second count. Then the totals of the material, and the cost of its checks. See
ADR 0016.
"""

import asyncio
import json
import re
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import func, select

from suro import doubt_check
from suro.database import Database
from suro.models import (
    Concept,
    DoubtCheck,
    DoubtedStatement,
    LedgerLine,
    Objective,
    TutorConversation,
)
from suro.settings import database_url

_IGNORED = re.compile(r"[\W_]+")


def normalised(statement: str) -> str:
    """The statement with no case, spaces, or punctuation."""
    return _IGNORED.sub("", statement.casefold())


@dataclass(frozen=True)
class Mark:
    page: int
    statement: str


def named_by_the_check(mark: Mark, check: list[Mark]) -> bool:
    """A doubt of the check has the same page, and one text contains the other."""
    text = normalised(mark.statement)
    if not text:
        return False
    for doubt in check:
        other = normalised(doubt.statement)
        if doubt.page == mark.page and other and (text in other or other in text):
            return True
    return False


def distinct(marks: list[Mark]) -> list[Mark]:
    """Each mark once, by its page and its normalised text."""
    found: dict[tuple[int, str], Mark] = {}
    for mark in marks:
        found.setdefault((mark.page, normalised(mark.statement)), mark)
    return list(found.values())


@dataclass(frozen=True)
class ObjectiveDoubts:
    title: str
    # "done", "not run", or the failure of the check: "broken", "refused", or "cut_off". A check
    # with a ledger line and no record is "failed", with the stop reason of the line.
    check: str
    # Each doubt and each mark once, by its page and its normalised text.
    check_doubts: list[Mark]
    tutor_marks: list[Mark]
    # The marks on pages that the check does not read: the pages of the concepts that the
    # objective builds on.
    not_read: list[Mark]
    # The marks on the objective's own pages that the check did not name. None if the check is not
    # done, because then no mark can be named.
    not_named: list[Mark] | None


@dataclass(frozen=True)
class MaterialDoubts:
    material_id: int
    objectives: list[ObjectiveDoubts]
    check_cost: Decimal


async def doubts(database: Database) -> list[MaterialDoubts]:
    async with database.transaction() as db:
        taught = (
            await db.execute(
                select(TutorConversation.material_id, Objective.id, Objective.title)
                .join(Objective, Objective.id == TutorConversation.objective_id)
                # A start that failed can leave a second conversation on an objective.
                .group_by(TutorConversation.material_id, Objective.id)
                .order_by(TutorConversation.material_id, Objective.position)
            )
        ).all()
        concepts = (await db.execute(select(Concept.objective_id, Concept.pages))).all()
        checks = {c.objective_id: c for c in (await db.scalars(select(DoubtCheck))).all()}
        statements = (
            await db.scalars(select(DoubtedStatement).order_by(DoubtedStatement.id))
        ).all()
        costs = {
            material_id: cost
            for material_id, cost in await db.execute(
                select(LedgerLine.material_id, func.sum(LedgerLine.cost))
                .where(LedgerLine.job == doubt_check.JOB)
                .group_by(LedgerLine.material_id)
            )
        }
        # The stop reason of the last check call of each material. A ledger line has a material
        # and no objective: see ADR 0016, point 7.
        calls = dict(
            (
                await db.execute(
                    select(LedgerLine.material_id, LedgerLine.stop_reason)
                    .where(LedgerLine.job == doubt_check.JOB)
                    .order_by(LedgerLine.id)
                )
            ).all()
        )
    # The pages that the check of each objective reads.
    own: dict[int, set[int]] = {}
    for objective_id, pages in concepts:
        own.setdefault(objective_id, set()).update(pages)
    materials: dict[int, list[ObjectiveDoubts]] = {}
    for material_id, objective_id, title in taught:
        mine = [s for s in statements if s.objective_id == objective_id]
        check = distinct([Mark(s.page, s.statement) for s in mine if s.named_by == "check"])
        marks = distinct([Mark(s.page, s.statement) for s in mine if s.named_by == "tutor"])
        read = own.get(objective_id, set())
        record = checks.get(objective_id)
        if record is not None:
            state = record.failure or "done"
        elif material_id in calls:
            # A check call with no record: it reached its time limit, or it had no reply.
            state = f"failed ({calls[material_id]})"
        else:
            state = "not run"
        materials.setdefault(material_id, []).append(
            ObjectiveDoubts(
                title=title,
                check=state,
                check_doubts=check,
                tutor_marks=marks,
                not_read=[m for m in marks if m.page not in read],
                not_named=None
                if state != "done"
                else [m for m in marks if m.page in read and not named_by_the_check(m, check)],
            )
        )
    return [
        MaterialDoubts(material_id, objectives, costs.get(material_id) or Decimal(0))
        for material_id, objectives in materials.items()
    ]


def _not_named(objectives: list[ObjectiveDoubts], unavailable: str) -> str:
    counted = [o.not_named for o in objectives if o.not_named is not None]
    if not counted:
        return f"not available, {unavailable}"
    text = str(sum(len(marks) for marks in counted))
    if left_out := len(objectives) - len(counted):
        text += f", objectives without a done check: {left_out}"
    return text


def _counts(objectives: list[ObjectiveDoubts], unavailable: str) -> str:
    """The counts of the objectives. `unavailable` says why no mark can be counted as not named."""
    return (
        f"doubts of the check: {sum(len(o.check_doubts) for o in objectives)}, "
        f"marks of the tutor: {sum(len(o.tutor_marks) for o in objectives)}, "
        f"marks on pages that the check did not read: {sum(len(o.not_read) for o in objectives)}, "
        f"marks that the check did not name: {_not_named(objectives, unavailable)}"
    )


def _quoted(text: str) -> str:
    """The text in quotes, with each character that is not printable escaped.

    The text comes from a model that read the learner's material, so a newline or an escape
    character could forge a line of the report or rewrite the owner's terminal.
    """
    return "".join(
        c if c.isprintable() else f"\\u{ord(c):04x}" for c in json.dumps(text, ensure_ascii=False)
    )


def lines(report: list[MaterialDoubts]) -> list[str]:
    if not report:
        return ["No objective has a tutor conversation yet."]
    out = []
    for material in report:
        out.append(f"Material {material.material_id}")
        for objective in material.objectives:
            out.append(f"  Objective {_quoted(objective.title)}: check {objective.check}")
            out.append(f"    {_counts([objective], f'the check is {objective.check}')}")
            out += [
                f"    Not named by the check: page {m.page}: {_quoted(m.statement)}"
                for m in objective.not_named or []
            ]
        out.append(f"  Totals: {_counts(material.objectives, 'no check is done')}")
        out.append(f"  Cost of the check: ${material.check_cost:.4f}")
    return out


async def _main() -> None:
    database = Database(database_url())
    try:
        report = await doubts(database)
    finally:
        await database.close()
    print("\n".join(lines(report)))


def main() -> None:
    asyncio.run(_main())


if __name__ == "__main__":
    main()
