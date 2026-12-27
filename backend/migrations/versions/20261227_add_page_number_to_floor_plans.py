"""間取り図に、PDF の何ページ目かの列を足す。

Revision ID: f2a86c13d9e4
Revises: a3f9c41d7b26
Create Date: 2026-12-27 22:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f2a86c13d9e4"
down_revision: str | Sequence[str] | None = "a3f9c41d7b26"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # これまでの間取り図は画像なので、1 ページ目
    op.add_column(
        "floor_plans",
        sa.Column("page_number", sa.Integer(), server_default=sa.text("1"), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("floor_plans", "page_number")
