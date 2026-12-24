"""質問したときの視点と、見ていたスキャンの列を足す。

Revision ID: 9d3f6a12c8e4
Revises: 5e1c8b7a42d6
Create Date: 2026-12-24 23:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "9d3f6a12c8e4"
down_revision: str | Sequence[str] | None = "5e1c8b7a42d6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("messages", sa.Column("property_scan_id", sa.BigInteger(), nullable=True))
    op.add_column("messages", sa.Column("viewpoint", postgresql.JSONB(), nullable=True))
    op.create_foreign_key(
        "messages_property_scan_id_fkey",
        "messages",
        "property_scans",
        ["property_scan_id"],
        ["id"],
    )


def downgrade() -> None:
    op.drop_column("messages", "viewpoint")
    op.drop_column("messages", "property_scan_id")
