"""The scripted OCR of the tests on scans and photos."""

from suro.database import refuse_inside_a_transaction
from suro.outside import OcrPage


class ScriptedOcr:
    """Gives the replies in order, and then finds no text. A reply can be an error to raise."""

    def __init__(self) -> None:
        self.replies: list[OcrPage | Exception] = []
        self.images: list[bytes] = []

    async def read(self, image: bytes) -> OcrPage:
        refuse_inside_a_transaction()
        self.images.append(image)
        reply = self.replies.pop(0) if self.replies else OcrPage("", 0.0)
        if isinstance(reply, Exception):
            raise reply
        return reply
