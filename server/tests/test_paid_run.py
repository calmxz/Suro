"""The script of a paid run, which must never reach the main database."""

import pytest
import uvicorn

from suro.settings import LOCAL_DATABASE_URL, database_url
from tests import paid_run


def test_the_server_of_a_paid_run_uses_the_copy(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SURO_DATABASE_URL", LOCAL_DATABASE_URL)
    reached: list[str] = []
    monkeypatch.setattr(uvicorn, "run", lambda *_, **__: reached.append(database_url()))
    monkeypatch.setattr("sys.argv", ["paid_run", "server"])

    paid_run.main()

    assert [url.rsplit("/", 1)[1] for url in reached] == ["suro_dev"]
