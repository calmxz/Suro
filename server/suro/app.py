from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict

from suro.database import Database
from suro.models import Greeting
from suro.outside import OutsideServices


class GreetingReply(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    text: str
    created_at: datetime


def create_app(database: Database, outside: OutsideServices, *, web_origin: str) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        yield
        await database.close()

    app = FastAPI(title="Suro", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware, allow_origins=[web_origin], allow_methods=["*"], allow_headers=["*"]
    )

    @app.post("/api/greetings", status_code=201, operation_id="createGreeting")
    async def create_greeting() -> GreetingReply:
        text = await outside.ai.reply("Greet the learner.")
        async with database.transaction() as db:
            greeting = Greeting(text=text, created_at=outside.clock.now())
            db.add(greeting)
            await db.flush()
            # Read the record back, so that the reply is what the database holds.
            await db.refresh(greeting)
        return GreetingReply.model_validate(greeting)

    return app
