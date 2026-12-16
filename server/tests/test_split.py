import httpx
import pytest
from sqlalchemy import func, select

from suro.database import Database
from suro.models import LedgerLine, Material, Objective
from suro.outside import AiReply
from tests.support import ScriptedAi, ai_reply, concept, make_pdf, objective, split_json


async def give_pdf(client: httpx.AsyncClient, pages: int = 3) -> int:
    response = await client.post(
        "/api/materials/pdf", files={"file": ("a.pdf", make_pdf(pages), "application/pdf")}
    )
    assert response.status_code == 202
    return response.json()["id"]


@pytest.mark.parametrize(
    "reply",
    [
        ai_reply(stop_reason="refusal", refusal_category="cyber"),
        ai_reply(stop_reason="max_tokens"),
        ai_reply("{not json"),
        ai_reply(split_json([])),
        ai_reply(split_json([objective("O1", [concept("C1"), concept("C2")], builds_on=("C9",))])),
        ai_reply(split_json([objective("O1", [concept("C1"), concept("C1")])])),
    ],
    ids=["refusal", "max_tokens", "invalid JSON", "no objectives", "unknown concept", "same id"],
)
async def test_an_unusable_reply_saves_nothing_and_still_writes_a_ledger_line(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, reply: AiReply
) -> None:
    # A refused or cut-off reply saves nothing, even when its text is a valid split.
    ai.replies = [reply]

    material_id = await give_pdf(client)

    shown = (await client.get(f"/api/materials/{material_id}")).json()
    assert (shown["state"], shown["session_name"], shown["objectives"]) == ("failed", None, [])
    async with empty_database.transaction() as db:
        assert await db.scalar(select(func.count()).select_from(Objective)) == 0
        line = (await db.scalars(select(LedgerLine))).one()
    assert (line.material_id, line.job, line.stop_reason) == (
        material_id,
        "split",
        reply.stop_reason,
    )
    assert line.refusal_category == reply.refusal_category
    assert line.output_tokens == 1000


BROKEN = [
    (
        [objective(f"O{o}", [concept(f"C{o}.{n}") for n in range(5)]) for o in range(7)],
        "The material has 35 concepts, more than 30.",
    ),
    ([objective("O1", [concept("C1")])], "O1 has 1 concepts, not 2 to 6."),
    (
        [objective("O1", [concept(f"C{n}") for n in range(1, 8)])],
        "O1 has 7 concepts, not 2 to 6.",
    ),
    (
        [objective("O1", [concept("C1", quote="word " * 61), concept("C2")])],
        "C1 has a quote of 61 words, not 1 to 60.",
    ),
    (
        [objective("O1", [concept("C1", quote=" "), concept("C2")])],
        "C1 has a quote of 0 words, not 1 to 60.",
    ),
    (
        [objective("O1", [concept("C1", pages=[]), concept("C2")])],
        "C1 names the pages [], not pages 1 to 3.",
    ),
    (
        [objective("O1", [concept("C1", pages=[2, 4]), concept("C2")])],
        "C1 names the pages [2, 4], not pages 1 to 3.",
    ),
    (
        [objective("O1", [concept("C1", "fact_or_definition") | {"questions": []}, concept("C2")])],
        "C1 is a fact with 0 questions, not 1.",
    ),
    (
        [
            objective(
                "O1", [concept("C1") | {"questions": concept("C9")["questions"][:1]}, concept("C2")]
            )
        ],
        "C1 is idea with the questions ['explain'], not 2 types.",
    ),
    (
        [
            objective(
                "O1",
                [concept("C1") | {"questions": concept("C9")["questions"][:1] * 2}, concept("C2")],
            )
        ],
        "C1 is idea with the questions ['explain', 'explain'], not 2 types.",
    ),
    (
        [objective("O1", [concept("C1"), concept("C2")], builds_on=("C2",))],
        "O1 builds on C2, which is not earlier.",
    ),
    (
        [
            objective("O1", [concept("C1"), concept("C2")], builds_on=("C3",)),
            objective("O2", [concept("C3"), concept("C4")]),
        ],
        "O1 builds on C3, which is not earlier.",
    ),
]


@pytest.mark.parametrize(("objectives", "rule"), BROKEN, ids=[rule for _, rule in BROKEN])
async def test_a_broken_rule_is_saved_with_the_material(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    objectives: list,
    rule: str,
) -> None:
    ai.replies = [ai_reply(split_json(objectives))]

    material_id = await give_pdf(client, pages=3)

    async with empty_database.transaction() as db:
        material = await db.get_one(Material, material_id)
    assert material.status == "ready"
    assert material.broken_rules == [rule]
    shown = (await client.get(f"/api/materials/{material_id}")).json()
    assert shown["state"] == "ready"
    assert "rule" not in str(shown)
