"""問い合わせの文に、添えたファイルと、引用したメモのテーブルを足す。

Revision ID: 3f8b2d6a91c4
Revises: 9a4d71c2e6b8
Create Date: 2026-12-31 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "3f8b2d6a91c4"
down_revision: str | Sequence[str] | None = "9a4d71c2e6b8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "inquiry_message_files",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("message_id", sa.BigInteger(), nullable=False),
        sa.Column("original_name", sa.Text(), nullable=False),
        sa.Column("content_type", sa.String(), nullable=False),
        sa.Column("bytes", sa.BigInteger(), nullable=False),
        sa.Column("path", sa.Text(), nullable=False),
        sa.Column("root", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(["message_id"], ["inquiry_messages.id"]),
        sa.ForeignKeyConstraint(["root"], ["storage_roots.name"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "inquiry_message_memos",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("message_id", sa.BigInteger(), nullable=False),
        sa.Column("memo_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(["message_id"], ["inquiry_messages.id"]),
        sa.ForeignKeyConstraint(["memo_id"], ["memos.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("inquiry_message_memos")
    op.drop_table("inquiry_message_files")
