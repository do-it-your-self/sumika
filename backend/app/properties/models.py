from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime, Double, ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import AutoId, Base
from app.property_categories.models import Category, PropertyCategory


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
    # 形は property_overview/schemas.py の PropertyOverview。まだ入れていなければ、空
    overview: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    # 日時を記録し始める前に登録した物件では、空
    created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # 物件の情報を最後に直した日時。公開の切り替えや画像の追加では変えない
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    scans: Mapped[list["PropertyScan"]] = relationship(order_by="PropertyScan.id")
    images: Mapped[list["PropertyImage"]] = relationship(order_by="PropertyImage.id")
    # 作った順
    categories: Mapped[list[Category]] = relationship(
        secondary=PropertyCategory.__table__, order_by=Category.id
    )

    @property
    def image_ids(self) -> list[int]:
        return [image.id for image in self.images]


class PropertyScan(Base):
    """物件のスキャン：内見で、どのスキャンのどの Splat を見せるか。"""

    __tablename__ = "property_scans"

    id: Mapped[AutoId]
    property_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("properties.id"))
    scan_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("scans.id"))
    splat_file_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("file_refs.id"))
    label: Mapped[str] = mapped_column(Text)
    is_default: Mapped[bool]
    # 階ごとの床の高さ（メートル）。低い順。初めて要るときに 3DGS から判定して入れ、会社が直す
    floor_heights_m: Mapped[list[float] | None] = mapped_column(JSONB(none_as_null=True))
    # 歩ける範囲を描く機能は、仕様を決め直すまで外している。描いたものが消えないように、カラムは残す
    walk_area: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))


class PropertyImage(Base):
    """物件の画像：足した順に並び、1 枚目を一覧のサムネイルに使う。

    中身は保存先にあり、ここには場所だけを持つ。
    """

    __tablename__ = "property_images"

    id: Mapped[AutoId]
    property_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("properties.id"))
    path: Mapped[str] = mapped_column(Text)
    root: Mapped[str] = mapped_column(ForeignKey("storage_roots.name"))
