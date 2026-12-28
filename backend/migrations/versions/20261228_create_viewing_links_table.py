"""内見用の URL のテーブルを作り、会話とメモを、URL ごとにも残せるようにする。

Revision ID: 9b3e6f2c84d1
Revises: f2a86c13d9e4
Create Date: 2026-12-28 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "9b3e6f2c84d1"
down_revision: str | Sequence[str] | None = "f2a86c13d9e4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "viewing_links",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("property_id", sa.BigInteger(), nullable=False),
        sa.Column("token", sa.Text(), nullable=False),
        sa.Column("password", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("disabled_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["property_id"], ["properties.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token"),
    )
    for table in ("conversations", "memos"):
        op.alter_column(table, "user_id", existing_type=sa.BigInteger(), nullable=True)
        op.add_column(table, sa.Column("viewing_link_id", sa.BigInteger(), nullable=True))
        op.create_foreign_key(
            f"{table}_viewing_link_id_fkey", table, "viewing_links", ["viewing_link_id"], ["id"]
        )


def downgrade() -> None:
    # URL ごとの会話とメモは、持ち主を表せなくなるので消す
    op.execute(
        "DELETE FROM messages USING conversations"
        " WHERE messages.conversation_id = conversations.id"
        " AND conversations.viewing_link_id IS NOT NULL"
    )
    for table in ("conversations", "memos"):
        op.execute(f"DELETE FROM {table} WHERE viewing_link_id IS NOT NULL")
        op.drop_column(table, "viewing_link_id")
        op.alter_column(table, "user_id", existing_type=sa.BigInteger(), nullable=False)
    op.drop_table("viewing_links")
