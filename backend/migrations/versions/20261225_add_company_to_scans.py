"""スキャンに、持ち主の会社の列を足す。

もう物件に付いているスキャンは、最初に付けた物件の会社のものにする。

Revision ID: 2c7e94d1b0a6
Revises: 9d3f6a12c8e4
Create Date: 2026-12-25 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "2c7e94d1b0a6"
down_revision: str | Sequence[str] | None = "9d3f6a12c8e4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("scans", sa.Column("company_id", sa.BigInteger(), nullable=True))
    op.create_foreign_key("scans_company_id_fkey", "scans", "companies", ["company_id"], ["id"])
    op.execute(
        """
        UPDATE scans SET company_id = first_use.company_id
        FROM (
            SELECT DISTINCT ON (property_scans.scan_id)
                property_scans.scan_id, properties.company_id
            FROM property_scans JOIN properties ON properties.id = property_scans.property_id
            ORDER BY property_scans.scan_id, property_scans.id
        ) AS first_use
        WHERE scans.id = first_use.scan_id
        """
    )


def downgrade() -> None:
    op.drop_column("scans", "company_id")
