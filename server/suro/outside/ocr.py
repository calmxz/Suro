"""The OCR service, which reads the text of a page image: see ocr/service.py and ADR 0031."""

import asyncio

lazy import httpx
lazy from google.auth.transport.requests import Request
lazy from google.oauth2 import id_token

from suro.database import refuse_inside_a_transaction
from suro.outside import OcrPage

# Seconds for one page. A sleeping service also needs some seconds to start.
TIME_LIMIT = 120


class OcrService:
    """The service at this address. Online, Google lets only Suro's service account in."""

    def __init__(self, url: str, *, signed: bool) -> None:
        self._url = url.rstrip("/")
        self._signed = signed

    async def read(self, image: bytes) -> OcrPage:
        refuse_inside_a_transaction()
        headers = {}
        if self._signed:
            token = await asyncio.to_thread(id_token.fetch_id_token, Request(), self._url)
            headers["Authorization"] = f"Bearer {token}"
        async with httpx.AsyncClient(timeout=TIME_LIMIT) as client:
            response = await client.post(f"{self._url}/read", content=image, headers=headers)
        response.raise_for_status()
        reply = response.json()
        # An older service sends no positions.
        boxes = tuple(
            (float(left), float(top), float(right), float(bottom))
            for left, top, right, bottom in reply.get("boxes", [])
        )
        return OcrPage(str(reply["text"]), float(reply["confidence"]), boxes)
