"""Refuses a forged request and a body that is too large, before the app reads the body."""

from fastapi import HTTPException
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from suro import intake

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

# Room for the multipart parts of a PDF, and for the JSON escapes of a text: one character
# can take 6 bytes. The exact check of 25 MB stays in intake.
BODY_LIMITS = {
    "/api/materials/text": (6 * intake.SIZE_LIMIT + 1024, intake.TOO_LONG_TEXT),
}
DEFAULT_BODY_LIMIT = (intake.SIZE_LIMIT + 1024 * 1024, intake.TOO_LARGE_FILE)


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
        limit, (status, message) = BODY_LIMITS.get(scope["path"], DEFAULT_BODY_LIMIT)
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
