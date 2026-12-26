import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from suro.assessment.assessment import add_assessment_routes
from suro.database import Database
from suro.gap.gap import add_gap_routes
from suro.guard import RequestGuard
from suro.material.materials import add_material_routes
from suro.outside import OutsideServices
from suro.quiz.quiz import add_quiz_routes
from suro.review.review import add_review_routes
from suro.sessions.deleting import delete_files
from suro.sessions.sessions import add_session_routes
from suro.teaching.teaching import add_teaching_routes
from suro.tutor.tutor import TutorForm
from suro.tutor.tutor_reply import TutorReplies


def create_app(
    database: Database,
    outside: OutsideServices,
    *,
    web_origin: str,
    allowed_hosts: list[str],
    tutor_form: TutorForm | None = None,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        # The files whose deletion failed before. A start does not wait for them.
        files = asyncio.create_task(delete_files(database, outside))
        yield
        files.cancel()
        await asyncio.wait([files])
        await database.close()

    app = FastAPI(title="Suro", lifespan=lifespan)
    app.add_middleware(RequestGuard, web_origin=web_origin)
    # Against DNS rebinding: a page of another site that reaches this server by its own name.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)
    # The last one is the outermost, so the learner app can read each refusal.
    app.add_middleware(
        CORSMiddleware, allow_origins=[web_origin], allow_methods=["*"], allow_headers=["*"]
    )
    add_material_routes(app, database, outside)
    replies = TutorReplies(database, outside, tutor_form or TutorForm())
    add_review_routes(app, database, outside, replies)
    add_teaching_routes(app, database, outside, replies)
    add_quiz_routes(app, database, outside, replies)
    add_gap_routes(app, database, outside, replies)
    add_assessment_routes(app, database, outside, replies)
    add_session_routes(app, database, outside)
    return app
