"""let a new try count for each open question

Revision ID: ae57c42fbad3
Revises: ba8bc8b50ebc
Create Date: 2026-12-29 20:08:23.350262

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "ae57c42fbad3"
down_revision: str | Sequence[str] | None = "ba8bc8b50ebc"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "try_questions",
        sa.Column("also_counts_for", sa.ARRAY(sa.Integer()), server_default="{}", nullable=False),
    )


def downgrade() -> None:
    """Downgrade schema. A new try then counts for its first question only.

    Saved verdicts and mastery records stay, and a new upgrade does not bring the links back.
    """
    op.drop_column("try_questions", "also_counts_for")
