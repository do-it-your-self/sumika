"""物件のスキャンに、会社が直した階の床の高さを足す。

Revision ID: 8c1e5f27b0d3
Revises: 3f8b2d6a91c4
Create Date: 2027-01-02 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "8c1e5f27b0d3"
down_revision: str | Sequence[str] | None = "3f8b2d6a91c4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "property_scans",
        sa.Column("floor_heights_m", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("property_scans", "floor_heights_m")
