"""間取り図を重ねる位置のテーブルを作る。

Revision ID: 3d5f0a86c7e2
Revises: 7a90c4e6b3d1
Create Date: 2026-12-25 02:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "3d5f0a86c7e2"
down_revision: str | Sequence[str] | None = "7a90c4e6b3d1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "floor_plans",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("property_scan_id", sa.BigInteger(), nullable=False),
        sa.Column("floor_height_m", sa.Double(), nullable=False),
        sa.Column("file_id", sa.BigInteger(), nullable=False),
        sa.Column("pins", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.ForeignKeyConstraint(["file_id"], ["property_document_files.id"]),
        sa.ForeignKeyConstraint(["property_scan_id"], ["property_scans.id"]),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("floor_plans")
