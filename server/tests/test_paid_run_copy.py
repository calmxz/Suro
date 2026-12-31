"""The actions that read and prepare the saved data of a paid run."""

from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta

import httpx
import pytest
from sqlalchemy import DateTime, text, update

from suro.assessment.assessment_models import AssessmentQuestion
from suro.database import Database
from suro.models import (
    Base,
    DoubtedStatement,
    FileToDelete,
    Material,
    QuizQuestion,
    TutorConversation,
)
from tests import paid_run_copy
from tests.assessment_support import (
    ask_check,
    ask_start,
    assessed,
    can_check,
    quizzed_all,
    start,
    write_asked,
)
from tests.gap_support import answer_try, at_try_question, later, tried
from tests.objective_support import quizzed_known
from tests.quiz_support import REFUSED, in_quiz, judged, ready, settled, taught, view
from tests.refusal_support import again, can_try_again, concept_of, quizzed_but_c1
from tests.review_support import in_review
from tests.support import FixedClock, ScriptedAi
from tests.teaching_support import handoff, rated, rows, said, send, started, tutor_requests

# These stay: the claim of a learner, and the lines that the limits of the month count. A new table
# with a time either moves in a pause, or gets its place here.
STAY = {"learners", "ledger_lines", "ocr_lines"}
MOVED: list[type[Base]] = [
    mapper.class_
    for mapper in Base.registry.mappers
    if mapper.class_.__tablename__ not in STAY
    and any(isinstance(column.type, DateTime) for column in mapper.class_.__table__.columns)
]


@pytest.fixture
async def as_copy(empty_database: Database, monkeypatch: pytest.MonkeyPatch) -> None:
    """The test database stands in for the copy."""
    async with empty_database.transaction() as db:
        name = await db.scalar(text("select current_database()"))
    monkeypatch.setattr(paid_run_copy, "COPY_DATABASE", name)


async def times(database: Database) -> dict[tuple[str, str, int], datetime | None]:
    """Every time of the tables of a session, by its table, its column, and its place."""
    found: dict[tuple[str, str, int], datetime | None] = {}
    for model in MOVED:
        saved: list[Base] = sorted(
            await rows(database, model),
            key=lambda row: [getattr(row, key.name) for key in type(row).__table__.primary_key],
        )
        for column in model.__table__.columns:
            if isinstance(column.type, DateTime):
                for place, row in enumerate(saved):
                    found[model.__tablename__, column.name, place] = getattr(row, column.name)
    return found


@pytest.mark.parametrize("action", ["pause", "refuse"])
async def test_an_action_that_writes_refuses_a_database_that_is_not_the_copy(
    client: httpx.AsyncClient, ai: ScriptedAi, empty_database: Database, action: str
) -> None:
    material_id = await quizzed_known(client, ai)
    concept_id = concept_of(await view(client, material_id), "C1")["id"]
    before = await times(empty_database), await view(client, material_id)
    arguments = [str(material_id), "2"] if action == "pause" else [str(concept_id)]

    with pytest.raises(SystemExit, match="changes only suro_dev"):
        await paid_run_copy.run(empty_database, [action, *arguments])

    assert (await times(empty_database), await view(client, material_id)) == before


@pytest.mark.usefixtures("as_copy")
async def test_after_a_pause_the_tutor_gets_a_handoff(
    client: httpx.AsyncClient, ai: ScriptedAi, empty_database: Database
) -> None:
    material_id = await started(client, ai)
    ai.scripts |= {"tutor_rating": rated("weak"), "tutor_move": [said("Once more.")]}

    await paid_run_copy.run(empty_database, ["pause", str(material_id), "2"])
    await send(client, material_id, "I am back.")

    assert 'You teach the objective "Objective O1"' in handoff(tutor_requests(ai)[-1])


@pytest.mark.usefixtures("as_copy")
async def test_after_a_pause_a_finished_final_assessment_is_not_an_open_check(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock, empty_database: Database
) -> None:
    material_id = await quizzed_all(client, ai)
    before = await assessed(client, ai, clock, material_id)
    assert can_check(before)

    await paid_run_copy.run(empty_database, ["pause", str(material_id), "48"])

    after = await view(client, material_id)
    # The results show their dates, which moved.
    for key in ("running", "check_on", "objective", "question", "complete", "explained"):
        assert after["assessment"][key] == before["assessment"][key]
    assert can_check(after) == can_check(before)
    ai.scripts["question_writer"] = [write_asked]
    assert (await ask_check(client, material_id, "C1")).status_code == 200
    assert (await view(client, material_id))["assessment"]["check_on"] == "Concept C1"


@pytest.mark.usefixtures("as_copy")
async def test_a_pause_moves_every_time_of_this_session_and_of_no_other_one(
    client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock, empty_database: Database
) -> None:
    with_tries = await at_try_question(client, ai)
    finished = await quizzed_all(client, ai)
    await assessed(client, ai, clock, finished)
    [first, *_] = await rows(empty_database, TutorConversation)
    async with empty_database.transaction() as db:
        db.add(
            DoubtedStatement(
                material_id=first.material_id,
                objective_id=first.objective_id,
                named_by="check",
                page=1,
                statement="A doubted sentence.",
                created_at=clock.time,
            )
        )
    before = await times(empty_database)
    assert {table for table, *_ in before} == {model.__tablename__ for model in MOVED}

    for material_id in (with_tries, finished):
        await paid_run_copy.run(empty_database, ["pause", str(material_id), "1.5"])

    after = await times(empty_database)
    interval = timedelta(hours=1.5)
    assert after == {key: time and time - interval for key, time in before.items()}


@pytest.mark.usefixtures("as_copy")
async def test_a_refused_concept_with_no_answer_can_be_explained_again(
    client: httpx.AsyncClient, ai: ScriptedAi, empty_database: Database
) -> None:
    material_id = await taught(client, ai)
    concept_id = concept_of(await view(client, material_id), "C1")["id"]

    await paid_run_copy.run(empty_database, ["refuse", str(concept_id)])

    shown = await view(client, material_id)
    assert concept_of(shown, "C1")["state"] == "unavailable"
    assert can_try_again(shown) == ["C1"]


@pytest.mark.usefixtures("as_copy")
async def test_a_refused_verdict_brings_a_new_question(
    client: httpx.AsyncClient, ai: ScriptedAi, empty_database: Database
) -> None:
    material_id = await quizzed_known(client, ai, "reteach")
    concept_id = concept_of(await view(client, material_id), "C1")["id"]
    assert can_try_again(await view(client, material_id)) == []

    await paid_run_copy.run(empty_database, ["refuse", str(concept_id)])

    assert can_try_again(await view(client, material_id)) == ["C1"]
    ai.scripts["tutor"] = [tried()]
    await again(client, material_id, "C1")
    assert "Suro could not check the answer" in str(tutor_requests(ai)[-1].messages[-1])


async def _after_new_try(client: httpx.AsyncClient, ai: ScriptedAi, verdict: str) -> int:
    material_id = await at_try_question(client, ai)
    ai.scripts["judge"] = [judged(verdict, "Why.", hint="Hint.")]
    assert (await answer_try(client, material_id, "Hm.")).status_code == 200
    await settled(client, material_id)
    return material_id


async def _finished(client: httpx.AsyncClient, ai: ScriptedAi, clock: FixedClock) -> int:
    material_id = await quizzed_all(client, ai)
    await assessed(client, ai, clock, material_id)
    return material_id


async def _assessment_started(client: httpx.AsyncClient, ai: ScriptedAi) -> int:
    material_id = await quizzed_all(client, ai)
    await start(client, material_id)
    return material_id


async def _refused_in_assessment(client: httpx.AsyncClient, ai: ScriptedAi) -> int:
    material_id = await quizzed_all(client, ai)
    ai.scripts["question_writer"] = [REFUSED]
    await ask_start(client, material_id)
    assert "C1" in can_try_again(await view(client, material_id))
    return material_id


async def _left_for_later(client: httpx.AsyncClient, ai: ScriptedAi) -> int:
    material_id = await quizzed_but_c1(client, ai)
    ai.scripts["tutor"] = [said("Here is C1.")]
    await again(client, material_id, "C1")
    assert (await later(client, material_id)).status_code == 200
    return material_id


@pytest.mark.usefixtures("as_copy")
@pytest.mark.parametrize(
    ("state", "name"),
    [
        ("two questions", "C2"),
        ("open new try", "C1"),
        ("new try with a gap", "C1"),
        ("new try with a move on", "C1"),
        ("quiz", "C1"),
        ("teaching", "C1"),
        ("teaching", "C5"),
        ("final assessment over", "C1"),
        ("final assessment started", "C1"),
        ("refused in the final assessment", "C1"),
        ("left for later", "C1"),
    ],
)
async def test_refuse_changes_nothing_where_no_refusal_could_lead(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    clock: FixedClock,
    empty_database: Database,
    state: str,
    name: str,
) -> None:
    starts: dict[str, Callable[[], Awaitable[int]]] = {
        "two questions": lambda: quizzed_known(client, ai),
        "open new try": lambda: at_try_question(client, ai),
        "new try with a gap": lambda: _after_new_try(client, ai, "probe"),
        "new try with a move on": lambda: _after_new_try(client, ai, "move_on"),
        "quiz": lambda: in_quiz(client, ai),
        "teaching": lambda: ready(client, ai),
        "final assessment over": lambda: _finished(client, ai, clock),
        "final assessment started": lambda: _assessment_started(client, ai),
        "refused in the final assessment": lambda: _refused_in_assessment(client, ai),
        "left for later": lambda: _left_for_later(client, ai),
    }
    material_id = await starts[state]()
    before = await view(client, material_id)

    with pytest.raises(SystemExit, match="cannot prepare this concept now"):
        await paid_run_copy.run(empty_database, ["refuse", str(concept_of(before, name)["id"])])

    assert await view(client, material_id) == before


async def test_the_questions_have_their_ids_also_before_suro_asks_them(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    empty_database: Database,
    capsys: pytest.CaptureFixture[str],
) -> None:
    await in_review(client, ai)
    of_other = {q.id for q in await rows(empty_database, QuizQuestion)}
    material_id = await quizzed_all(client, ai)
    await start(client, material_id)

    await paid_run_copy.run(empty_database, ["questions", str(material_id)])

    printed = capsys.readouterr().out.splitlines()
    of_quiz = {q.id for q in await rows(empty_database, QuizQuestion)} - of_other
    written = await rows(empty_database, AssessmentQuestion)
    assert [line.split(" | ")[0] for line in printed] == [
        *(f"quiz {id_}" for id_ in sorted(of_quiz)),
        *(f"assessment {id_}" for id_ in sorted(q.id for q in written)),
    ]
    not_asked = [q for q in written if q.asked_at is None]
    assert not_asked
    for question in not_asked:
        [line] = [line for line in printed if line.startswith(f"assessment {question.id} |")]
        assert repr(question.question) in line


async def test_the_files_name_their_material(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    empty_database: Database,
    capsys: pytest.CaptureFixture[str],
) -> None:
    material_id = await started(client, ai)
    [conversation] = await rows(empty_database, TutorConversation)
    async with empty_database.transaction() as db:
        await db.execute(update(Material).values(file_id="file_of_material"))

    await paid_run_copy.run(empty_database, ["files"])

    assert capsys.readouterr().out.splitlines() == [
        f"material {material_id} file_of_material",
        f"conversation of material {material_id} {conversation.file_id}",
    ]


async def test_the_files_name_one_that_a_deleted_session_left(
    client: httpx.AsyncClient,
    ai: ScriptedAi,
    empty_database: Database,
    capsys: pytest.CaptureFixture[str],
) -> None:
    material_id = await started(client, ai)
    ai.keeps = {f"file_scripted_{n}" for n in range(1, len(ai.uploads) + 1)}
    assert (await client.delete(f"/api/materials/{material_id}")).status_code == 200
    left = [f.name for f in await rows(empty_database, FileToDelete) if f.service == "anthropic"]
    assert left

    await paid_run_copy.run(empty_database, ["files"])

    assert capsys.readouterr().out.splitlines() == [f"of a deleted session {n}" for n in left]


@pytest.mark.usefixtures("as_copy")
@pytest.mark.parametrize("hours", ["0", "nan", "inf", "1e300"])
async def test_pause_refuses_hours_that_it_cannot_use(empty_database: Database, hours: str) -> None:
    with pytest.raises(SystemExit, match="Give a number of hours"):
        await paid_run_copy.run(empty_database, ["pause", "1", hours])


@pytest.mark.usefixtures("as_copy")
@pytest.mark.parametrize("arguments", [["pause", "99", "2"], ["refuse", "99"], ["questions", "99"]])
async def test_an_action_names_an_id_that_does_not_exist(
    empty_database: Database, arguments: list[str]
) -> None:
    with pytest.raises(SystemExit, match=r"There is no \w+ 99\."):
        await paid_run_copy.run(empty_database, arguments)
