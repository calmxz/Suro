"""The scripted OCR of the browser tests."""

import io

from PIL import Image

from suro.database import refuse_inside_a_transaction
from suro.outside import OcrPage
from tests.support import reading_json, reading_page

# The model reads this on a cyan photo, and the OCR finds none of the items: 7 questions.
DOUBTED_READING = reading_json(
    reading_page(
        1,
        "The plague came in 1341.",
        dates=["1341"],
        numbers=["25"],
        names=["Milan", "Genoa", "Siena"],
        terms=["fleas", "rats"],
    )
)


class BrowserOcr:
    """The color of a page chooses the reply: a green page has a text, the OCR of a red one fails,
    a cyan one has a text that the model reads in another way, and any other page has no text."""

    def __init__(self) -> None:
        # It read a cyan photo, and the split of its material has not started.
        self.doubts = False

    async def read(self, image: bytes) -> OcrPage:
        refuse_inside_a_transaction()
        page = Image.open(io.BytesIO(image)).convert("RGB").resize((1, 1))
        red, green, blue = page.tobytes()
        if red > max(green, blue) + 40:
            raise ConnectionError("The scripted OCR fails.")
        if green > max(red, blue) + 40:
            return OcrPage("Cells make energy from food. Cells need oxygen.", 0.99)
        if min(green, blue) > red + 40:
            self.doubts = True
            text = "The plague came to Europe in 1347.\nIt killed many people."
            return OcrPage(text, 0.99, ((0.1, 0.1, 0.9, 0.15), (0.1, 0.8, 0.9, 0.85)))
        return OcrPage("", 0.0)
