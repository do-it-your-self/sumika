from typing import Any

from sqlalchemy import BigInteger, Double, ForeignKey, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, backref, mapped_column, relationship

from app.database import AutoId, Base
from app.property_documents.models import PropertyDocumentFile


class FloorPlan(Base):
    """間取り図：資料に添えた画像か PDF の 1 ページを、物件のスキャンの、どの階のどこに重ねるか。

    どの階かは、部屋と同じように、床の高さで持つ。
    """

    __tablename__ = "floor_plans"

    id: Mapped[AutoId]
    property_scan_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("property_scans.id"))
    floor_height_m: Mapped[float] = mapped_column(Double)
    file_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("property_document_files.id"))
    # 1 から始まる。画像のファイルは 1
    page_number: Mapped[int] = mapped_column(server_default=text("1"))
    # 画像と床で、同じ所を指す 2 つの点
    pins: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)

    # 資料から画像を消すと、間取り図からも外れる
    file: Mapped[PropertyDocumentFile] = relationship(
        backref=backref("floor_plans", cascade="all, delete-orphan")
    )
