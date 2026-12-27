"""会社のカテゴリーと、物件に付けたカテゴリーのテーブルを作る。

Revision ID: c58e2d7f10b4
Revises: a3f9c41d7b26
Create Date: 2026-12-27 22:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c58e2d7f10b4"
down_revision: str | Sequence[str] | None = "a3f9c41d7b26"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "categories",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("company_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "property_categories",
        sa.Column("property_id", sa.BigInteger(), nullable=False),
        sa.Column("category_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(["property_id"], ["properties.id"]),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"]),
        sa.PrimaryKeyConstraint("property_id", "category_id"),
    )


def downgrade() -> None:
    op.drop_table("property_categories")
    op.drop_table("categories")
