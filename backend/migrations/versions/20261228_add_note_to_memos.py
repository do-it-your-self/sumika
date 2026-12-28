"""メモに、ノートの文字と、ノートの紙の手書きの列を足す。

Revision ID: c41e7a90b2d5
Revises: c47d19a5e8b2
Create Date: 2026-12-28 23:40:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "c41e7a90b2d5"
down_revision: str | Sequence[str] | None = "c47d19a5e8b2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # すでにあるメモは、ノートに何も書いていないことにする
    op.add_column("memos", sa.Column("text", sa.Text(), server_default="", nullable=False))
    op.add_column(
        "memos",
        sa.Column("note_strokes", postgresql.JSONB(), server_default="[]", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("memos", "note_strokes")
    op.drop_column("memos", "text")
