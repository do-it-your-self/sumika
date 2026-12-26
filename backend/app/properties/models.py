from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime, Double, ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import AutoId, Base


class Property(Base):
    """物件：内見できる家。"""

    __tablename__ = "properties"

    id: Mapped[AutoId]
    company_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("companies.id"))
    name: Mapped[str] = mapped_column(Text)
    address: Mapped[str] = mapped_column(Text)
    deal_type: Mapped[str]
    price_yen: Mapped[int | None] = mapped_column(BigInteger)
    layout: Mapped[str] = mapped_column(Text)
    floor_area_m2: Mapped[float] = mapped_column(Double)
    published: Mapped[bool]
    listed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    scans: Mapped[list["PropertyScan"]] = relationship(order_by="PropertyScan.id")
    thumbnail: Mapped["PropertyThumbnail | None"] = relationship()

    @property
    def thumbnail_id(self) -> int | None:
        if self.thumbnail is None:
            return None
        return self.thumbnail.id


class PropertyScan(Base):
    """物件のスキャン：内見で、どのスキャンのどの Splat を見せるか。"""

    __tablename__ = "property_scans"

    id: Mapped[AutoId]
    property_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("properties.id"))
    scan_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("scans.id"))
    splat_file_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("file_refs.id"))
    label: Mapped[str] = mapped_column(Text)
    is_default: Mapped[bool]
    # 形は walk_area/schemas.py の WalkArea。まだ描いていなければ、空
    walk_area: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))


class PropertyThumbnail(Base):
    """物件のサムネイル：物件に 1 つまで。中身は保存先にあり、ここには場所だけを持つ。

    差し替えるときは、行を作り直す。番号が変わるので、画面が古い画像を使い続けない。
    """

    __tablename__ = "property_thumbnails"

    id: Mapped[AutoId]
    property_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("properties.id"), unique=True)
    path: Mapped[str] = mapped_column(Text)
    root: Mapped[str] = mapped_column(ForeignKey("storage_roots.name"))
