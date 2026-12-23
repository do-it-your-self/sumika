from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime, ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import AutoId, Base


class Entity(Base):
    """事実の対象：スキャン、床の段、部屋、物、窓とドア、関係、写真のどれか。"""

    __tablename__ = "entities"

    id: Mapped[AutoId]
    # scans からも entities を指すので、この外部キーは両方のテーブルができてから付ける
    scan_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("scans.id", name="entities_scan_id_fkey", use_alter=True)
    )
    type: Mapped[str]
    ref: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Fact(Base):
    """事実：対象についての値 1 つ。上書きせず、あとから変えるのは status だけ。"""

    __tablename__ = "facts"

    id: Mapped[AutoId]
    subject_entity_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("entities.id"))
    key: Mapped[str] = mapped_column(ForeignKey("fact_keys.key"))
    value: Mapped[Any] = mapped_column(JSONB, nullable=False)
    unit: Mapped[str | None]
    frame: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str]
    method: Mapped[dict[str, Any]] = mapped_column(JSONB)
    uncertainty: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    evidence: Mapped[list[Any] | None] = mapped_column(JSONB(none_as_null=True))
    status: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[str] = mapped_column(Text)
    supersedes_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("facts.id"))
