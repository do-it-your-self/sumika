"""スキャンから測った長さと、床の高さの値を消す。

Revision ID: 5c1e9a7d42b6
Revises: 3f8b2d6a91c4
Create Date: 2027-01-02 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "5c1e9a7d42b6"
down_revision: str | Sequence[str] | None = "3f8b2d6a91c4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

LENGTH_KEYS = (
    "level.height_m",
    "opening.width_m",
    "opening.height_m",
    "opening.sill_height_m",
    "opening.head_height_m",
    "opening.height_above_outside_ground_m",
    "relation.distance_m",
    "relation.horizontal_distance_m",
    "relation.vertical_offset_m",
)


def upgrade() -> None:
    # API で入れた値は残す。スキャンの読み込みで入った値は、
    # 出どころが人や AI でも、スキャンから測ったもの
    keys = sa.bindparam("keys", LENGTH_KEYS, expanding=True)
    measured = "SELECT id FROM facts WHERE created_by = 'app.scan_loading' AND key IN :keys"
    op.execute(
        sa.text(
            f"UPDATE facts SET supersedes_id = NULL WHERE supersedes_id IN ({measured})"
        ).bindparams(keys)
    )
    op.execute(sa.text(f"DELETE FROM facts WHERE id IN ({measured})").bindparams(keys))


def downgrade() -> None:
    """消した値は戻せない。"""
