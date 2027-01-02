"""Refuses a request with no valid token, a forged one, and a body that is too large."""

from fastapi import HTTPException
from starlette.datastructures import Headers
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from suro.material import intake, photos
from suro.outside import Access, NoKeysNow
from suro.sessions import sessions
from suro.teaching import teaching

# Outside /api, so Cloudflare does not pass it on.
AWAKE_PATH = "/jobs/awake"

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

# Room for the multipart parts of a PDF, and for the JSON escapes of a text: one character
# can take 6 bytes. The exact check of 25 MB stays in intake.
BODY_LIMITS = {
    "/api/materials/photos": (intake.SIZE_LIMIT + 1024 * 1024, photos.TOO_LARGE),
    "/api/materials/text": (6 * intake.SIZE_LIMIT + 1024, intake.TOO_LONG_TEXT),
}
# The paths that hold a material's number, by their end.
BODY_LIMITS_BY_END = {
    "/objectives/change": (6 * teaching.MESSAGE_LIMIT + 1024, teaching.TOO_LONG_MESSAGE),
    # The numbers of the objectives.
    "/objectives/order": (16 * 1024, teaching.TOO_LONG_MESSAGE),
    "/objectives/removed": (1024, teaching.TOO_LONG_MESSAGE),
    "/objectives/know": (1024, teaching.TOO_LONG_MESSAGE),
    "/objectives/question-types": (1024, teaching.TOO_LONG_MESSAGE),
    "/teaching/messages": (6 * teaching.MESSAGE_LIMIT + 1024, teaching.TOO_LONG_MESSAGE),
    "/continue": (1024, teaching.TOO_LONG_MESSAGE),
    "/teaching/offer": (1024, teaching.TOO_LONG_MESSAGE),
    "/quiz/answers": (6 * teaching.MESSAGE_LIMIT + 1024, teaching.TOO_LONG_MESSAGE),
    "/assessment/answers": (6 * teaching.MESSAGE_LIMIT + 1024, teaching.TOO_LONG_MESSAGE),
    "/assessment/check": (1024, teaching.TOO_LONG_MESSAGE),
    "/name": (6 * 1024, sessions.TOO_LONG_NAME),
    "/archived": (1024, sessions.TOO_LONG_NAME),
    "/gap/work": (1024, teaching.TOO_LONG_MESSAGE),
    "/gap/again": (1024, teaching.TOO_LONG_MESSAGE),
    "/gap/explain": (6 * teaching.MESSAGE_LIMIT + 1024, teaching.TOO_LONG_MESSAGE),
    "/gap/ask": (6 * teaching.MESSAGE_LIMIT + 1024, teaching.TOO_LONG_MESSAGE),
    "/gap/answers": (6 * teaching.MESSAGE_LIMIT + 1024, teaching.TOO_LONG_MESSAGE),
}
# An answer to a question on a reading, whose path ends with the number of the question.
READING_LIMIT = (6 * 1024, teaching.TOO_LONG_MESSAGE)
DEFAULT_BODY_LIMIT = (intake.SIZE_LIMIT + 1024 * 1024, intake.TOO_LARGE_FILE)


def body_limit(path: str) -> tuple[int, tuple[int, str]]:
    if path in BODY_LIMITS:
        return BODY_LIMITS[path]
    if "/readings/" in path:
        return READING_LIMIT
    ends = (limit for end, limit in BODY_LIMITS_BY_END.items() if path.endswith(end))
    return next(ends, DEFAULT_BODY_LIMIT)


class RequestGuard:
    def __init__(self, app: ASGIApp, *, web_origin: str) -> None:
        self.app = app
        self.web_origin = web_origin

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] in SAFE_METHODS:
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        # A web page in the owner's browser can post a form here and spend money.
        origin = headers.get("origin")
        if origin is not None and origin != self.web_origin:
            response = JSONResponse({"detail": "Requests from other sites are refused."}, 403)
            await response(scope, receive, send)
            return
        limit, (status, message) = body_limit(scope["path"])
        length = headers.get("content-length", "")
        if length.isdigit() and int(length) > limit:
            await JSONResponse({"detail": message}, status)(scope, receive, send)
            return
        received = 0

        async def counted() -> Message:
            nonlocal received
            event = await receive()
            received += len(event.get("body", b""))
            if received > limit:
                raise HTTPException(status, message)
            return event

        await self.app(scope, counted, send)


class AccessGuard:
    """Refuses every request that did not come through Cloudflare Access.

    The address of the server is public, so a request can go around Cloudflare: see ADR 0030.
    Only the path of the scheduled job wants the token of the job instead.
    """

    def __init__(self, app: ASGIApp, *, access: Access, job: Access | None) -> None:
        self.app = app
        self.access = access
        self.job = job

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "lifespan":
            headers = Headers(scope=scope)
            if scope["path"] == AWAKE_PATH:
                access, token = self.job, headers.get("authorization", "").removeprefix("Bearer ")
            else:
                access, token = self.access, headers.get("cf-access-jwt-assertion", "")
            try:
                allowed = access is not None and token != "" and await access.allows(token)
            except NoKeysNow:
                # With no message, because the learner app asks again after such an answer.
                await Response(status_code=503)(scope, receive, send)
                return
            if not allowed:
                message = "Suro does not know who you are. Reload the page to sign in again."
                await JSONResponse({"detail": message}, 403)(scope, receive, send)
                return
        await self.app(scope, receive, send)
