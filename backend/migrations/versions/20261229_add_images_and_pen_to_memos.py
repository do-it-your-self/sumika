"""メモに、ノートに貼った画像の列を足し、ノートの手書きの線に色と太さを持たせる。

Revision ID: 9a4d71c2e6b8
Revises: e5b20c8f61a7
Create Date: 2026-12-29 22:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "9a4d71c2e6b8"
down_revision: str | Sequence[str] | None = "e5b20c8f61a7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "memos", sa.Column("images", postgresql.JSONB(), server_default="[]", nullable=False)
    )
    # 線は、点の並びから、点の並びと色と太さになる。すでにある線は、黒のふつうの太さにする
    op.execute(
        """
        UPDATE memos SET note_strokes = (
            SELECT jsonb_agg(
                jsonb_build_object('points', line, 'color', 'black', 'width', 'medium')
                ORDER BY position
            )
            FROM jsonb_array_elements(note_strokes) WITH ORDINALITY AS lines (line, position)
        )
        WHERE jsonb_array_length(note_strokes) > 0
        """
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE memos SET note_strokes = (
            SELECT jsonb_agg(line -> 'points' ORDER BY position)
            FROM jsonb_array_elements(note_strokes) WITH ORDINALITY AS lines (line, position)
        )
        WHERE jsonb_array_length(note_strokes) > 0
        """
    )
    op.drop_column("memos", "images")
