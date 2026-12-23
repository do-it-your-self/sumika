from sqlalchemy import Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class FactKey(Base):
    """事実の種類：床の高さ、窓の幅など。"""

    __tablename__ = "fact_keys"

    key: Mapped[str] = mapped_column(primary_key=True)
    applies_to: Mapped[list[str]] = mapped_column(JSONB)
    value_type: Mapped[str]
    unit: Mapped[str | None]
    ja: Mapped[str] = mapped_column(Text)
    values: Mapped[list[str] | None] = mapped_column(JSONB(none_as_null=True))


class RelationKind(Base):
    """関係の種類：近い、下にあるなど。"""

    __tablename__ = "relation_kinds"

    kind: Mapped[str] = mapped_column(primary_key=True)
    ja: Mapped[str] = mapped_column(Text)
    symmetric: Mapped[bool]
    about: Mapped[str] = mapped_column(Text)
