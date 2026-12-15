"""The server for the browser tests: real code, its own database, scripted outside services."""

import asyncio
import os

import uvicorn

from suro.app import create_app
from suro.database import Database
from suro.outside import OutsideServices, ScriptedAi
from tests.support import FixedClock, prepare_test_database


async def main() -> None:
    app = create_app(
        Database(await prepare_test_database("suro_browser_test")),
        OutsideServices(ai=ScriptedAi("Hello from the script."), clock=FixedClock()),
        web_origin=os.environ["SURO_WEB_ORIGIN"],
    )
    port = int(os.environ["PORT"])
    await uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port)).serve()


asyncio.run(main())
