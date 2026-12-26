"""物件のサムネイルのテーブルを作る。

Revision ID: 6a3e9c1f72d8
Revises: 3d5f0a86c7e2
Create Date: 2026-12-26 22:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "6a3e9c1f72d8"
down_revision: str | Sequence[str] | None = "3d5f0a86c7e2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "property_thumbnails",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("property_id", sa.BigInteger(), nullable=False),
        sa.Column("path", sa.Text(), nullable=False),
        sa.Column("root", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(["property_id"], ["properties.id"]),
        sa.ForeignKeyConstraint(["root"], ["storage_roots.name"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("property_id"),
    )


def downgrade() -> None:
    op.drop_table("property_thumbnails")
