"""ask about a reading of a scan

Revision ID: 3c1f0a7d52be
Revises: 30eee27ea01c
Create Date: 2027-01-02 13:10:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "3c1f0a7d52be"
down_revision: str | Sequence[str] | None = "30eee27ea01c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "reading_questions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("material_id", sa.Integer(), nullable=False),
        sa.Column("page", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("read", sa.String(), nullable=False),
        sa.Column("answer", sa.String(), nullable=True),
        sa.Column("typed", sa.String(), nullable=True),
        sa.ForeignKeyConstraint(
            ["material_id"],
            ["materials.id"],
            name=op.f("fk_reading_questions_material_id_materials"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reading_questions")),
    )
    op.create_index(op.f("ix_reading_questions_material_id"), "reading_questions", ["material_id"])
    op.add_column(
        "pages",
        sa.Column(
            "boxes", sa.ARRAY(sa.Double(), dimensions=2), server_default="{}", nullable=False
        ),
    )
    op.add_column(
        "materials",
        sa.Column("readings_closed", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("materials", "readings_closed")
    op.drop_column("pages", "boxes")
    op.drop_index(op.f("ix_reading_questions_material_id"), table_name="reading_questions")
    op.drop_table("reading_questions")
