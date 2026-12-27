"""物件に、物件概要（交通、費用、建物、契約、設備）の列を足す。

Revision ID: e4c71a9d3f58
Revises: d82b5f04a6e1
Create Date: 2026-12-27 15:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "e4c71a9d3f58"
down_revision: str | Sequence[str] | None = "d82b5f04a6e1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "properties",
        sa.Column("overview", postgresql.JSONB(none_as_null=True), nullable=True),
    )


def downgrade() -> None:
    # 入れてあった物件概要は失われる
    op.drop_column("properties", "overview")
