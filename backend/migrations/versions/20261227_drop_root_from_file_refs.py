"""スキャンのファイルの場所から、保存先の列を外し、scans/ から始まるパスだけにする。

Revision ID: b7d0c52e8f14
Revises: e4c71a9d3f58
Create Date: 2026-12-27 17:00:00.000000

"""

from collections.abc import Sequence
from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision: str = "b7d0c52e8f14"
down_revision: str | Sequence[str] | None = "e4c71a9d3f58"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # path は、もともと scans/ から始まる。絶対パスは、保存先の data の行だけが持っていた
    op.drop_column("file_refs", "root")
    op.execute("DELETE FROM storage_roots WHERE name = 'data'")


def downgrade() -> None:
    # 前の場所は残っていないので、このファイルのあるフォルダーの data/ にする
    data_dir = Path(__file__).resolve().parents[3] / "data"
    op.execute(
        sa.text(
            "INSERT INTO storage_roots (name, storage, location) VALUES ('data', 'local', :folder)"
        ).bindparams(folder=data_dir.as_posix())
    )
    op.add_column("file_refs", sa.Column("root", sa.String(), nullable=True))
    op.execute("UPDATE file_refs SET root = 'data'")
    op.alter_column("file_refs", "root", nullable=False)
    op.create_foreign_key("file_refs_root_fkey", "file_refs", "storage_roots", ["root"], ["name"])
