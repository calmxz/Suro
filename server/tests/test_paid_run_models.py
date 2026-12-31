"""The model and the effort that the server of a paid run gives to a job."""

import httpx
import pytest
import uvicorn

from suro.database import Database
from suro.models import TutorConversation
from suro.settings import LOCAL_DATABASE_URL
from tests import paid_run
from tests.assessment_support import quizzed_all, start, write_asked
from tests.support import ScriptedAi, ledger_lines
from tests.teaching_support import rated, rows, send, started, tutor_requests


def served_with(monkeypatch: pytest.MonkeyPatch, *choices: str) -> dict[str, tuple[str, str]]:
    """The model and the effort of each job, at the moment when the server of a paid run starts."""
    served: dict[str, tuple[str, str]] = {}

    def note_the_settings(*_: object, **__: object) -> None:
        served.update({job: (m.MODEL, m.EFFORT) for job, m in paid_run.JOBS.items()})

    monkeypatch.setattr(uvicorn, "run", note_the_settings)
    for module in paid_run.JOBS.values():
        # The test puts back what the script changes.
        monkeypatch.setattr(module, "MODEL", module.MODEL)
        monkeypatch.setattr(module, "EFFORT", module.EFFORT)
    monkeypatch.setattr("sys.argv", ["paid_run", "server", *choices])
    paid_run.main()
    return served


def test_the_server_of_a_paid_run_gives_a_job_the_chosen_model_and_effort_and_no_other_job(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SURO_DATABASE_URL", LOCAL_DATABASE_URL)
    own = served_with(monkeypatch)

    chosen = served_with(monkeypatch, "split=claude-sonnet-5-6:low", "tutor=claude-sonnet-5-6:high")

    assert chosen == own | {
        "split": ("claude-sonnet-5-6", "low"),
        "tutor": ("claude-sonnet-5-6", "high"),
    }


@pytest.mark.parametrize(
    "choice",
    [
        "split",
        "split=claude-sonnet-5-6",
        "splits=claude-sonnet-5-6:low",
        "split=claude-sonnet-56:low",
        "split=claude-sonnet-5-6:lowest",
    ],
)
def test_the_server_of_a_paid_run_does_not_start_with_a_choice_that_it_does_not_know(
    monkeypatch: pytest.MonkeyPatch, choice: str
) -> None:
    started: list[object] = []
    monkeypatch.setattr(uvicorn, "run", lambda *_, **__: started.append(1))
    monkeypatch.setattr("sys.argv", ["paid_run", "server", choice])

    with pytest.raises(SystemExit, match=choice):
        paid_run.main()

    assert started == []


async def test_the_chosen_model_and_effort_reach_the_calls_and_the_ledger(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SURO_DATABASE_URL", LOCAL_DATABASE_URL)
    served_with(monkeypatch, *(f"{job}=claude-sonnet-5-6:low" for job in paid_run.JOBS))
    ai.scripts["question_writer"] = [write_asked]

    material_id = await quizzed_all(client, ai)
    await start(client, material_id)

    asked = {(r.job, r.model, r.effort) for r in ai.requests}
    assert {job for job, *_ in asked} >= {"split", "doubt_check", "judge", "question_writer"}
    assert {(model, effort) for _, model, effort in asked} == {("claude-sonnet-5-6", "low")}
    lines = await ledger_lines(empty_database)
    assert {(line.model_asked, line.effort) for line in lines} == {("claude-sonnet-5-6", "low")}


async def test_the_chosen_model_and_effort_of_the_tutor_reach_its_conversation_and_every_call(
    client: httpx.AsyncClient,
    empty_database: Database,
    ai: ScriptedAi,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SURO_DATABASE_URL", LOCAL_DATABASE_URL)
    served_with(monkeypatch, "tutor=claude-sonnet-5-6:low")
    ai.scripts["tutor_rating"] = rated("weak")

    material_id = await started(client, ai)
    await send(client, material_id, "Energy.")

    [conversation] = await rows(empty_database, TutorConversation)
    assert (conversation.model, conversation.effort) == ("claude-sonnet-5-6", "low")
    assert [(r.job, r.model, r.effort) for r in tutor_requests(ai)] == [
        (job, "claude-sonnet-5-6", "low") for job in ("tutor", "tutor_rating", "tutor_move")
    ]
