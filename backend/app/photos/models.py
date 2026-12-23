from sqlalchemy import BigInteger, Double, ForeignKey, Integer, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import AutoId, Base
from app.scans.models import FileRef, Scan


class Camera(Base):
    """カメラ：撮ったカメラの、焦点距離や画像の中心。"""

    __tablename__ = "cameras"

    id: Mapped[AutoId]
    scan_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("scans.id"))
    colmap_id: Mapped[int] = mapped_column(Integer)
    model: Mapped[str]
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    fx: Mapped[float] = mapped_column(Double)
    fy: Mapped[float] = mapped_column(Double)
    cx: Mapped[float] = mapped_column(Double)
    cy: Mapped[float] = mapped_column(Double)
    params: Mapped[list[float]] = mapped_column(JSONB)


class Photo(Base):
    """写真：写真 1 枚と、COLMAP が求めた姿勢。

    姿勢は、COLMAP の座標をカメラの座標に移す向き（四元数）と移動。
    """

    __tablename__ = "photos"

    id: Mapped[AutoId]
    scan_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("scans.id"))
    entity_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("entities.id"))
    name: Mapped[str] = mapped_column(Text)
    camera_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("cameras.id"))
    qw: Mapped[float] = mapped_column(Double)
    qx: Mapped[float] = mapped_column(Double)
    qy: Mapped[float] = mapped_column(Double)
    qz: Mapped[float] = mapped_column(Double)
    tx: Mapped[float] = mapped_column(Double)
    ty: Mapped[float] = mapped_column(Double)
    tz: Mapped[float] = mapped_column(Double)
    kind: Mapped[str]
    used_for_training: Mapped[bool]
    frame_index: Mapped[int | None] = mapped_column(Integer)
    time_s: Mapped[float | None] = mapped_column(Double)
    blur: Mapped[float | None] = mapped_column(Double)
    image_file_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("file_refs.id"))
    mask_file_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("file_refs.id"))
    scores_file_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("file_refs.id"))

    scan: Mapped[Scan] = relationship()
    camera: Mapped[Camera] = relationship()
    image_file: Mapped[FileRef] = relationship(foreign_keys=[image_file_id])
