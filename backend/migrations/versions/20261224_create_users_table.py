"""一般ユーザーのテーブルを作る。

Revision ID: 7a04d5b9218c
Revises: f14fb4a4423a
Create Date: 2026-12-24 02:46:00.180205

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "7a04d5b9218c"
down_revision: str | Sequence[str] | None = "f14fb4a4423a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("cognito_sub", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("cognito_sub"),
    )


def downgrade() -> None:
    op.drop_table("users")
