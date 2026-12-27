"""物件に、登録した日時と、情報を最後に直した日時の列を足す。

Revision ID: a3f9c41d7b26
Revises: b7d0c52e8f14
Create Date: 2026-12-27 20:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a3f9c41d7b26"
down_revision: str | Sequence[str] | None = "b7d0c52e8f14"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # すでにある物件の日時は分からないので、空のままにする
    op.add_column("properties", sa.Column("created_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("properties", sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("properties", "updated_at")
    op.drop_column("properties", "created_at")
