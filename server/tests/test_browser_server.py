import asyncio
import os
import socket
import subprocess
import sys

import pytest
from sqlalchemy import NullPool, text
from sqlalchemy.ext.asyncio import create_async_engine

from suro.settings import database_url
from tests.support import SERVER_FOLDER, prepare_test_database

pytestmark = pytest.mark.database


def run_second_server(port: int) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "tests.browser_server"],
        check=False,
        cwd=SERVER_FOLDER,
        env=os.environ | {"PORT": str(port), "SURO_WEB_ORIGIN": "http://web.test"},
        capture_output=True,
        text=True,
        timeout=60,
    )


async def test_a_scripted_server_leaves_the_database_alone_when_its_port_is_in_use() -> None:
    with socket.create_server(("127.0.0.1", 0)) as running:
        port = running.getsockname()[1]
        url = await prepare_test_database(f"suro_browser_{port}_test")
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with engine.begin() as connection:
                await connection.execute(text("CREATE TABLE of_the_running_server ()"))

            second = await asyncio.to_thread(run_second_server, port)

            async with engine.connect() as connection:
                kept = await connection.scalar(text("SELECT to_regclass('of_the_running_server')"))
        finally:
            # The port is a new one at each run, so nothing would replace this database later.
            main = create_async_engine(
                database_url(), isolation_level="AUTOCOMMIT", poolclass=NullPool
            )
            async with main.connect() as connection:
                name = engine.url.database
                await connection.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))

    assert second.returncode != 0
    assert str(port) in second.stderr
    assert kept == "of_the_running_server"
