import httpx
import pytest
from sqlalchemy import func, select

from suro.database import Database
from suro.models import BuildsOn, Concept, Material, Objective
from suro.outside import AiReply
from tests.pdf_support import make_pdf
from tests.support import (
    ScriptedAi,
    ai_reply,
    concept,
    give_pdf,
    ledger_lines,
    objective,
    off_schema,
    split_json,
)


@pytest.mark.parametrize(
    "reply",
    [
        ai_reply(stop_reason="refusal", refusal_category="cyber"),
        ai_reply(stop_reason="max_tokens"),
        off_schema(),
        ai_reply("{not json"),
        ai_reply(split_json([])),
        ai_reply(split_json([objective("O1", []), objective("O2", [])])),
    ],
    ids=["refusal", "max_tokens", "off schema", "invalid JSON", "no objectives", "no concepts"],
)
async def test_an_unusable_reply_saves_nothing_and_still_writes_a_ledger_line(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi, reply: AiReply
) -> None:
    # A refused or cut-off reply saves nothing, even when its text is a valid split.
    ai.replies = [reply]

    material_id = await give_pdf(client)

    shown = (await client.get(f"/api/materials/{material_id}")).json()
    state = "too_long" if reply.stop_reason == "max_tokens" else "refused"
    assert (shown["state"], shown["session_name"], shown["objectives"]) == (state, "a", [])
    async with empty_database.transaction() as db:
        assert await db.scalar(select(func.count()).select_from(Objective)) == 0
    [line] = await ledger_lines(empty_database, job="split")
    assert (line.material_id, line.job, line.stop_reason) == (
        material_id,
        "split",
        reply.stop_reason,
    )
    assert line.refusal_category == reply.refusal_category
    assert line.output_tokens == 1000


async def test_the_split_forbids_a_quiz_question_that_gives_away_the_answer_to_another_one(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    await give_pdf(client)

    [split] = [request for request in ai.requests if request.job == "split"]
    text = split.messages[0]["content"][-1]["text"]
    assert "No quiz question states a rule, a fact, or a result that another quiz question" in text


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


async def saved_split(database: Database) -> tuple[Material, list[Concept], list[BuildsOn]]:
    async with database.transaction() as db:
        material = (await db.scalars(select(Material))).one()
        concepts = list((await db.scalars(select(Concept).order_by(Concept.id))).all())
        builds_on = list((await db.scalars(select(BuildsOn))).all())
    return material, concepts, builds_on


async def test_a_reference_to_no_concept_is_left_out_and_saved_as_a_broken_rule(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.replies = [
        ai_reply(
            split_json(
                [
                    objective("O1", [concept("C1"), concept("C2")]),
                    objective("O2", [concept("C3"), concept("C4")], builds_on=("C1", "C9")),
                ]
            )
        )
    ]

    await give_pdf(client)

    material, concepts, builds_on = await saved_split(empty_database)
    assert material.status == "ready"
    assert material.broken_rules == ["O2 builds on C9, which no concept has."]
    assert [b.concept_id for b in builds_on] == [concepts[0].id]


async def test_two_concepts_with_one_id_are_both_saved_and_a_reference_goes_to_the_first(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    ai.replies = [
        ai_reply(
            split_json(
                [
                    objective("O1", [concept("C1"), concept("C1") | {"name": "The second C1"}]),
                    objective("O2", [concept("C3"), concept("C4")], builds_on=("C1",)),
                ]
            )
        )
    ]

    await give_pdf(client)

    material, concepts, builds_on = await saved_split(empty_database)
    assert material.status == "ready"
    assert material.broken_rules == ["C1 is the id of 2 concepts."]
    assert [c.name for c in concepts] == ["Concept C1", "The second C1", "Concept C3", "Concept C4"]
    assert [b.concept_id for b in builds_on] == [concepts[0].id]


async def test_an_objective_with_no_concepts_is_shown_in_its_order(
    client: httpx.AsyncClient, ai: ScriptedAi
) -> None:
    ai.replies = [
        ai_reply(split_json([objective("O1", []), objective("O2", [concept("C1"), concept("C2")])]))
    ]

    material_id = await give_pdf(client)

    shown = (await client.get(f"/api/materials/{material_id}")).json()
    assert [(o["title"], o["concepts"], o["can_quiz"]) for o in shown["objectives"]] == [
        ("Objective O1", [], False),
        ("Objective O2", [{"name": "Concept C1"}, {"name": "Concept C2"}], True),
    ]


@pytest.mark.parametrize(
    "stop_reason", ["suro:too_long", "model_context_window_exceeded", "max_tokens"]
)
async def test_a_material_too_long_for_the_model_shows_as_too_long(
    client: httpx.AsyncClient, ai: ScriptedAi, stop_reason: str
) -> None:
    ai.replies = [ai_reply(stop_reason=stop_reason), ai_reply()]

    pdf = make_pdf()
    material_id = await give_pdf(client, pdf)
    shown = (await client.get(f"/api/materials/{material_id}")).json()
    asked = len(ai.requests)
    again = await give_pdf(client, pdf)
    other = await give_pdf(client)

    assert (shown["state"], shown["objectives"]) == ("too_long", [])
    # The same material would be too long again, so Suro pays for no second reading.
    assert (again, ai.jobs().count("split")) == (material_id, 2)
    assert len(ai.requests) == 2 * asked
    assert (await client.get(f"/api/materials/{other}")).json()["state"] == "ready"


async def test_a_nul_character_and_a_page_outside_the_material_do_not_throw_the_split_away(
    client: httpx.AsyncClient, empty_database: Database, ai: ScriptedAi
) -> None:
    big = 2**40
    first = concept("C1", pages=[1, big], quote="Cells\u0000 make energy.")
    ai.replies = [
        ai_reply(split_json([objective("O1", [first, concept("C2")])], session_name="Cells\u0000"))
    ]

    await give_pdf(client, pages=3)

    material, concepts, _ = await saved_split(empty_database)
    assert (material.status, material.session_name) == ("ready", "Cells")
    assert (concepts[0].quote, concepts[0].pages) == ("Cells make energy.", [1])
    assert material.broken_rules == [f"C1 names the pages [1, {big}], not pages 1 to 3."]
