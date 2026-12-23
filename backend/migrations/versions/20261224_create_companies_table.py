"""不動産会社のテーブルを作る。

Revision ID: 3c9e51b7a2d4
Revises: 7a04d5b9218c
Create Date: 2026-12-24 06:23:38.969669

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "3c9e51b7a2d4"
down_revision: str | Sequence[str] | None = "7a04d5b9218c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "companies",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("cognito_sub", sa.String(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("cognito_sub"),
    )


def downgrade() -> None:
    op.drop_table("companies")
