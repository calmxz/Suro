"""The start of the server, which a learner waits for when the server slept."""

import asyncio
import os
import runpy
import subprocess
import sys
import threading

import pytest

from suro.app import create_app
from suro.database import Database
from suro.outside import OutsideServices
from suro.outside.storage import LocalStorage
from tests.support import SERVER_FOLDER, FixedClock, ScriptedAi

pytestmark = pytest.mark.slow

ONLINE = {
    "K_SERVICE": "suro",
    "SURO_DATABASE_URL": "postgresql+asyncpg://nobody@127.0.0.1:1/none",
    "SURO_WEB_ORIGIN": "https://suro.example",
    "SURO_ALLOWED_HOSTS": "suro.test",
    "SURO_MATERIAL_BUCKET": "bucket",
    "SURO_ACCESS_TEAM": "suro.cloudflareaccess.test",
    "SURO_ACCESS_AUD": "aud",
    "SURO_JOB_ACCOUNT": "job@suro.test",
    "SURO_OCR_URL": "https://ocr.suro.test",
    "ANTHROPIC_FEDERATION_RULE_ID": "fdrl_1",
    "ANTHROPIC_ORGANIZATION_ID": "org-1",
}


def run(code: str, settings: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    # A process of its own, because the tests load every library.
    environment = {name: value for name, value in os.environ.items() if name not in ONLINE}
    return subprocess.run(
        [sys.executable, "-c", code],
        check=False,
        cwd=SERVER_FOLDER,
        env=environment | (settings or {}),
        capture_output=True,
        text=True,
    )


ASK = """
import asyncio, httpx, suro.main
async def ask():
    transport = httpx.ASGITransport(app=suro.main.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://suro.test") as client:
        print((await client.get("/api/materials")).status_code)
asyncio.run(ask())
"""


def test_the_server_on_cloud_run_refuses_a_request_with_no_token() -> None:
    result = run(ASK, ONLINE)

    assert result.stdout.strip() == "403", result.stderr


@pytest.mark.parametrize("missing", [name for name in ONLINE if name != "K_SERVICE"])
def test_the_server_does_not_start_on_cloud_run_without_a_setting(
    missing: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    refuses_to_start(monkeypatch, missing, " ")


def test_a_team_with_the_start_of_an_address_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    refuses_to_start(monkeypatch, "SURO_ACCESS_TEAM", "https://suro.example")


def refuses_to_start(monkeypatch: pytest.MonkeyPatch, setting: str, value: str) -> None:
    for name, right in ONLINE.items():
        monkeypatch.setenv(name, right)
    monkeypatch.setenv(setting, value)

    with pytest.raises(RuntimeError, match=setting):
        runpy.run_module("suro.main")


@pytest.mark.parametrize("only", ["ANTHROPIC_FEDERATION_RULE_ID", "ANTHROPIC_ORGANIZATION_ID"])
def test_this_computer_does_not_start_with_one_of_the_two_keyless_settings(
    only: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ONLINE:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv(only, ONLINE[only])

    both = "ANTHROPIC_FEDERATION_RULE_ID and ANTHROPIC_ORGANIZATION_ID"
    with pytest.raises(RuntimeError, match=both):
        runpy.run_module("suro.main")


def test_this_computer_needs_no_setting() -> None:
    result = run("import suro.main; print(suro.main.outside.access, suro.main.outside.job)")

    assert result.stdout.strip() == "None None", result.stderr


LOADED = "print([name for name in ('anthropic', 'google.cloud.storage', 'pypdf') if name in sys.modules])"


def test_the_start_does_not_load_what_the_first_page_does_not_need() -> None:
    assert run(f"import sys, suro.main; {LOADED}").stdout.strip() == "[]"


def test_the_server_loads_the_ai_library_after_its_start() -> None:
    code = f"import sys, suro.main; suro.main.outside.after_start(); {LOADED}"

    assert run(code).stdout.strip() == "['anthropic']"


async def test_the_app_runs_after_start_when_it_has_started(
    empty_database: Database, clock: FixedClock, storage: LocalStorage
) -> None:
    ran = threading.Event()
    outside = OutsideServices(ScriptedAi(), clock, storage, after_start=ran.set)
    app = create_app(
        empty_database, outside, web_origin="http://web.test", allowed_hosts=["suro.test"]
    )

    async with app.router.lifespan_context(app):
        assert await asyncio.to_thread(ran.wait, 10)


FIRST_CALL = """
import asyncio, sys, time
from suro.outside import anthropic

load = anthropic.load_libraries

def slow_load():
    load()
    time.sleep(1)

async def main():
    anthropic.load_libraries = slow_load
    longest = last = 0.0
    call = asyncio.create_task(anthropic.AnthropicAi().client())
    last = time.monotonic()
    while not call.done():
        await asyncio.sleep(0.01)
        longest, last = max(longest, time.monotonic() - last), time.monotonic()
    print("free" if longest < 0.5 else f"blocked for {longest:.1f} s")

asyncio.run(main())
"""


def test_the_first_ai_call_does_not_block_the_server_while_the_library_loads() -> None:
    result = run(FIRST_CALL, {"ANTHROPIC_API_KEY": "test"})

    assert result.stdout.strip() == "free", result.stderr
