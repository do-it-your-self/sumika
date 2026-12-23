from typing import Any

from sqlalchemy import BigInteger, ForeignKey, ForeignKeyConstraint, Integer, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import AutoId, Base
from app.facts.models import Entity
from app.photos.models import Photo


class LabelSet(Base):
    """ラベルの一覧：SAM 3 に頼んだ名前の組。"""

    __tablename__ = "label_sets"

    id: Mapped[AutoId]
    scan_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("scans.id"))
    name: Mapped[str] = mapped_column(Text)
    method: Mapped[dict[str, Any]] = mapped_column(JSONB)


class Label(Base):
    """ラベル：物の名前 1 つ。"""

    __tablename__ = "labels"

    label_set_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("label_sets.id"), primary_key=True
    )
    label_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    ja: Mapped[str] = mapped_column(Text)
    kind: Mapped[str]


class SplatFlagSet(Base):
    """粒の印：Splat のどの粒がどの物かのファイル。粒ごとの値は DB に入れない。"""

    __tablename__ = "splat_flag_sets"

    id: Mapped[AutoId]
    scan_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("scans.id"))
    label_set_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("label_sets.id"))
    splat_file_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("file_refs.id"))
    labels_file_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("file_refs.id"))
    objects_file_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("file_refs.id"))
    meta_file_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("file_refs.id"))
    splat_count: Mapped[int] = mapped_column(Integer)
    splat_sha256: Mapped[str | None]
    method: Mapped[dict[str, Any]] = mapped_column(JSONB)


class SceneObject(Base):
    """物：1 つの物（粒のまとまり）。local_id は、印のファイルの中での番号。"""

    __tablename__ = "objects"
    __table_args__ = (
        ForeignKeyConstraint(
            ["label_set_id", "label_id"], ["labels.label_set_id", "labels.label_id"]
        ),
    )

    id: Mapped[AutoId]
    scan_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("scans.id"))
    entity_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("entities.id"))
    flag_set_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("splat_flag_sets.id"))
    local_id: Mapped[int] = mapped_column(Integer)
    label_set_id: Mapped[int] = mapped_column(BigInteger)
    label_id: Mapped[int] = mapped_column(Integer)
    splat_count: Mapped[int] = mapped_column(Integer)
    box_min: Mapped[list[float]] = mapped_column(JSONB)
    box_max: Mapped[list[float]] = mapped_column(JSONB)
    thumbnail_photo_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("photos.id"))

    label: Mapped[Label] = relationship()
    opening: Mapped["Opening | None"] = relationship(back_populates="object")
    thumbnail_photo: Mapped[Photo | None] = relationship()


class ObjectPhoto(Base):
    """物の写る写真：物が写っている写真と、その順位。"""

    __tablename__ = "object_photos"

    object_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("objects.id"), primary_key=True)
    photo_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("photos.id"), primary_key=True)
    rank: Mapped[int] = mapped_column(Integer)
    visible_splats: Mapped[int] = mapped_column(Integer)
    agreeing_splats: Mapped[int] = mapped_column(Integer)
    box_px: Mapped[list[int]] = mapped_column(JSONB)
    in_frame: Mapped[bool]

    photo: Mapped[Photo] = relationship()


class Opening(Base):
    """窓とドア：窓かドアである物。寸法は事実に持つ。"""

    __tablename__ = "openings"

    id: Mapped[AutoId]
    scan_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("scans.id"))
    entity_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("entities.id"))
    object_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("objects.id"))
    kind: Mapped[str]

    entity: Mapped[Entity] = relationship()
    object: Mapped[SceneObject] = relationship(back_populates="opening")
