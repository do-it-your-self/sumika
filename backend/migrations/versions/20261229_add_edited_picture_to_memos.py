"""メモに、AI で変える前と後の画像の置き場所の列を足す。

Revision ID: e5b20c8f61a7
Revises: c41e7a90b2d5
Create Date: 2026-12-29 19:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e5b20c8f61a7"
down_revision: str | Sequence[str] | None = "c41e7a90b2d5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("memos", sa.Column("original_picture_path", sa.Text(), nullable=True))
    op.add_column("memos", sa.Column("edited_picture_path", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("memos", "edited_picture_path")
    op.drop_column("memos", "original_picture_path")
