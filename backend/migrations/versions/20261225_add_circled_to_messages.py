"""質問のときに画面を囲んだ所の列を足す。

Revision ID: 7a90c4e6b3d1
Revises: 8b41c6e0f3d9
Create Date: 2026-12-25 01:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "7a90c4e6b3d1"
down_revision: str | Sequence[str] | None = "8b41c6e0f3d9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("messages", sa.Column("circled", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("messages", "circled")
