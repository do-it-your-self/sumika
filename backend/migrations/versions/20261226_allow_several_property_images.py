"""物件のサムネイルのテーブルを、複数の画像を持てるものに変える。

いまのサムネイルは、そのまま物件の 1 枚目の画像になる。

Revision ID: d82b5f04a6e1
Revises: 6a3e9c1f72d8
Create Date: 2026-12-26 23:30:00.000000

"""

from collections.abc import Sequence

from alembic import op

revision: str = "d82b5f04a6e1"
down_revision: str | Sequence[str] | None = "6a3e9c1f72d8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD, NEW = "property_thumbnails", "property_images"
CONSTRAINTS = ("pkey", "property_id_fkey", "root_fkey")


def upgrade() -> None:
    op.drop_constraint(f"{OLD}_property_id_key", OLD, type_="unique")
    rename(OLD, NEW)


def downgrade() -> None:
    # 物件に 1 枚しか持てなくなるので、2 枚目からは失われる
    op.execute(
        f"DELETE FROM {NEW} WHERE id NOT IN (SELECT min(id) FROM {NEW} GROUP BY property_id)"
    )
    rename(NEW, OLD)
    op.create_unique_constraint(f"{OLD}_property_id_key", OLD, ["property_id"])


def rename(old: str, new: str) -> None:
    op.rename_table(old, new)
    op.execute(f"ALTER SEQUENCE {old}_id_seq RENAME TO {new}_id_seq")
    for name in CONSTRAINTS:
        op.execute(f"ALTER TABLE {new} RENAME CONSTRAINT {old}_{name} TO {new}_{name}")
