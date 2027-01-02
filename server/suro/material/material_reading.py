"""What the step of a material does: the pages, the reading check, and the split."""

import asyncio
import logging
from datetime import datetime
from functools import partial

from sqlalchemy import select, update

from suro.database import Database
from suro.material import intake, page_ocr, reading, split, text_layer
from suro.material.material_view import State
from suro.material.objective_saving import save_split
from suro.material.ocr_models import OcrLine
from suro.material.reading_questions import ask_about_readings
from suro.models import Material, Page
from suro.outside import OutsideServices
from suro.saving import save
from suro.tutor.tutor_queries import scans_of, unreadable_pages

log = logging.getLogger(__name__)

# The suffix and the media type of a file of each kind of material.
FILE_TYPES = {"pdf": ("pdf", "application/pdf"), "text": ("txt", "text/plain")}


async def mark_splitting(database: Database, material_id: int, started_at: datetime) -> None:
    """Records that the pages are read, if the step is still the one that started at this time."""
    async with database.transaction() as db:
        await db.execute(
            update(Material)
            .where(Material.id == material_id, Material.step_started_at == started_at)
            .values(status="splitting")
        )


class MaterialReader:
    """The work of each step of a material. The caller saves the state that it returns."""

    def __init__(self, database: Database, outside: OutsideServices) -> None:
        self._database = database
        self._outside = outside

    async def _update(self, material_id: int, **values: str) -> None:
        async with self._database.transaction() as db:
            await db.execute(update(Material).where(Material.id == material_id).values(values))

    async def read(self, data: bytes, material: Material) -> State:
        """Own copy and text layer, then the AI's part if Suro can read every page."""
        suffix, _ = FILE_TYPES[material.kind]
        if material.kind == "pdf":
            data = await text_layer.repaired_pdf(data)
        copy_path = await self._outside.storage.save(f"material-{material.id}.{suffix}", data)
        await self._update(material.id, copy_path=copy_path)
        ocr = None
        if material.kind == "text":
            pages = await text_layer.text_layer_of_text(data.decode())
        else:
            pages = await text_layer.text_layer_of_pdf(data)
            if self._outside.ocr is not None and any(page.needs_ocr for page in pages):
                ocr = await page_ocr.read_scans(self._outside.ocr, data, pages)
                pages = ocr.pages
        async with self._database.transaction() as db:
            if ocr is not None:
                db.add(
                    OcrLine(
                        learner_id=material.learner_id,
                        material_id=material.id,
                        pages=ocr.sent,
                        seconds=ocr.seconds,
                        created_at=self._outside.clock.now(),
                    )
                )
            db.add_all(
                Page(
                    material_id=material.id,
                    number=number,
                    text=page.text,
                    unreadable_reason=page.unreadable_reason,
                    read_from=page.read_from,
                    boxes=list(page.boxes),
                )
                for number, page in enumerate(pages, 1)
            )
        # The learner decides before anything is paid. A page with no text can be a diagram.
        reasons = {page.unreadable_reason for page in pages}
        if "picture" not in reasons and not any(page.readable for page in pages):
            return "unreadable"
        if any(page.unreadable_reason for page in pages):
            return "unreadable_pages"
        return await self._read_on(material, data, pages)

    async def read_after_pause(self, material: Material, *, use_as_pictures: bool) -> State:
        if material.copy_path is None:
            raise RuntimeError(f"The material {material.id} has no own copy.")
        data = await self._outside.storage.load(material.copy_path)
        async with self._database.transaction() as db:
            if use_as_pictures:
                await db.execute(
                    update(Page)
                    .where(Page.material_id == material.id, Page.unreadable_reason == "picture")
                    .values(unreadable_reason=None, read_from="picture")
                )
            rows = await db.scalars(
                select(Page).where(Page.material_id == material.id).order_by(Page.number)
            )
            pages = [
                text_layer.PageText(row.text, row.unreadable_reason, row.read_from) for row in rows
            ]
        return await self._read_on(material, data, pages)

    async def _read_on(
        self, material: Material, data: bytes, pages: list[text_layer.PageText]
    ) -> State:
        """The AI's part of the step: upload once, the reading check, the split."""
        pasted_text = material.kind == "text"
        unreadable = {n for n, page in enumerate(pages, 1) if page.unreadable_reason}
        suffix, media_type = FILE_TYPES[material.kind]
        # The model never sees a page that the learner left out, and the numbers stay.
        if pasted_text:
            texts = ["" if page.unreadable_reason else page.text for page in pages]
            upload = (await asyncio.to_thread(intake.marked_pages, texts)).encode()
        elif unreadable:
            upload = await text_layer.blanked_pdf(data, unreadable)
        else:
            upload = data
        file_id = await self._outside.ai.upload(
            f"material-{material.id}.{suffix}", upload, media_type
        )
        await self._update(material.id, file_id=file_id)
        await reading.check_reading(
            self._database,
            self._outside,
            learner_id=material.learner_id,
            material_id=material.id,
            file_id=file_id,
            data=data,
            pages=pages,
            pasted_text=pasted_text,
        )
        # Only in memory, for the end of this step. The database gets it from mark_splitting.
        material.status = "splitting"
        # When the write fails, the paid reading still goes on to the split.
        await save(
            partial(mark_splitting, self._database, material.id, material.step_started_at),
            log,
            retry="Suro could not record the split of the material %d. It tries again in %d s.",
            lost="The split of the material %d is not recorded. The screen still says that Suro "
            "checks the pages. If the end of the step is not recorded either, the material fails.",
            retry_args=(material.id,),
            lost_args=(material.id,),
        )
        return await self._split_up(material, file_id)

    async def split_again(self, material: Material) -> State:
        """Only the split. The reading of the pages is saved, and it is not paid again."""
        if material.file_id is None:
            raise RuntimeError(f"The material {material.id} has no file at Anthropic.")
        return await self._split_up(material, material.file_id)

    async def _split_up(self, material: Material, file_id: str) -> State:
        async with self._database.transaction() as db:
            unreadable = await unreadable_pages(db, material.id)
            scans = await scans_of(db, material.id)
        result = await split.split(
            self._database,
            self._outside,
            learner_id=material.learner_id,
            material_id=material.id,
            file_id=file_id,
            pasted_text=material.kind == "text",
            scans=scans,
        )
        broken = split.broken_rules(result, material.page_count, unreadable)
        kept = split.without_left_out(result, material.page_count, unreadable)
        async with self._database.transaction() as db:
            await save_split(db, material.id, kept, broken)
            # In this transaction, so that a split that is tried again cannot ask twice.
            asked = await ask_about_readings(db, material.id)
        if asked is not None:
            log.warning("The material %d has %d questions on a reading.", material.id, asked)
        return "ready"
