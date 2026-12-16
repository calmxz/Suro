from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from suro.database import Database
from suro.materials import add_material_routes
from suro.outside import OutsideServices


def create_app(database: Database, outside: OutsideServices, *, web_origin: str) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        yield
        await database.close()

    app = FastAPI(title="Suro", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware, allow_origins=[web_origin], allow_methods=["*"], allow_headers=["*"]
    )
    add_material_routes(app, database, outside)
    return app
