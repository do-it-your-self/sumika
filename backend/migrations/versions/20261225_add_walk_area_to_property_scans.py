"""物件のスキャンに、歩ける範囲と最初に立つ位置の列を足す。

Revision ID: 7f1b3d95e2c8
Revises: 8b41c6e0f3d9
Create Date: 2026-12-25 01:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "7f1b3d95e2c8"
down_revision: str | Sequence[str] | None = "8b41c6e0f3d9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("property_scans", sa.Column("walk_area", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("property_scans", "walk_area")
