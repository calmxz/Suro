"""The ledger of the OCR."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from suro.models import Base


class OcrLine(Base):
    """The OCR of one material. It costs server time and no AI budget, so ledger_lines has no
    line for it: see ADR 0031."""

    __tablename__ = "ocr_lines"

    id: Mapped[int] = mapped_column(primary_key=True)
    learner_id: Mapped[int] = mapped_column(ForeignKey("learners.id"))
    # None after the learner deleted the session.
    material_id: Mapped[int | None] = mapped_column(ForeignKey("materials.id", ondelete="SET NULL"))
    # The pages that Suro sent, also when the OCR failed.
    pages: Mapped[int]
    seconds: Mapped[float]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
