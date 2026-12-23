from sqlalchemy import BigInteger, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import AutoId, Base
from app.facts.models import Entity


class Level(Base):
    """床の段：外の地面や、各階の床。名前や高さは事実に持つ。"""

    __tablename__ = "levels"

    id: Mapped[AutoId]
    scan_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("scans.id"))
    entity_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("entities.id"))

    entity: Mapped[Entity] = relationship()


class Space(Base):
    """部屋や場所：部屋や玄関。名前と形は事実に持つ。"""

    __tablename__ = "spaces"

    id: Mapped[AutoId]
    scan_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("scans.id"))
    entity_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("entities.id"))


class Relation(Base):
    """関係：主の対象と相手の対象の関係。距離は事実に持つ。"""

    __tablename__ = "relations"

    id: Mapped[AutoId]
    scan_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("scans.id"))
    entity_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("entities.id"))
    kind: Mapped[str] = mapped_column(ForeignKey("relation_kinds.kind"))
    subject_entity_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("entities.id"))
    target_entity_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("entities.id"))

    target: Mapped[Entity] = relationship(foreign_keys=[target_entity_id])
