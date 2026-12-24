"""防犯の指摘の文のテーブルを作る。

Revision ID: b7d15e80c3f2
Revises: 7f1b3d95e2c8
Create Date: 2026-12-25 01:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b7d15e80c3f2"
down_revision: str | Sequence[str] | None = "7f1b3d95e2c8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "security_note_texts",
        sa.Column("opening_id", sa.BigInteger(), autoincrement=False, nullable=False),
        sa.Column("basis", sa.Text(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["opening_id"], ["openings.id"]),
        sa.PrimaryKeyConstraint("opening_id"),
    )


def downgrade() -> None:
    op.drop_table("security_note_texts")
