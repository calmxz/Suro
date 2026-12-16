"""The server for the browser tests: real code, its own database, scripted outside services."""

import asyncio
import os
import tempfile
from pathlib import Path

import uvicorn

from suro.app import create_app
from suro.database import Database
from suro.outside import TOO_LONG, AiReply, AiRequest, LocalStorage, OutsideServices
from tests.support import FixedClock, ScriptedAi, ai_reply, prepare_test_database


class BrowserAi(ScriptedAi):
    """Refuses the split of a material that holds the words "Suro fails this split".

    The words "Suro finds this too long" make the material too long for the model.
    """

    async def send(self, request: AiRequest) -> AiReply:
        file_id = request.messages[0]["content"][0]["source"]["file_id"]
        _, data, _ = self.uploads[int(file_id.rsplit("_", 1)[1]) - 1]
        if b"Suro fails this split" in data:
            return ai_reply(stop_reason="refusal", refusal_category="cyber")
        if b"Suro finds this too long" in data:
            return ai_reply(stop_reason=TOO_LONG, attempts=[])
        return await super().send(request)


async def main() -> None:
    with tempfile.TemporaryDirectory() as folder:
        outside = OutsideServices(
            ai=BrowserAi(), clock=FixedClock(), storage=LocalStorage(Path(folder))
        )
        app = create_app(
            Database(await prepare_test_database("suro_browser_test")),
            outside,
            web_origin=os.environ["SURO_WEB_ORIGIN"],
            allowed_hosts=["127.0.0.1"],
        )
        port = int(os.environ["PORT"])
        await uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port)).serve()


asyncio.run(main())
