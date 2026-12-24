"""物件の資料のテーブルを作る。

Revision ID: 9b9d4f67f4d8
Revises: f752b93fce6a
Create Date: 2026-12-24 15:27:52.853206

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "9b9d4f67f4d8"
down_revision: str | Sequence[str] | None = "f752b93fce6a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "property_documents",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("property_id", sa.BigInteger(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("body_md", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["property_id"], ["properties.id"]),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("property_documents")
