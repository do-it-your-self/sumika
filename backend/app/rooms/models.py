from sqlalchemy import BigInteger, Double, ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import AutoId, Base


class Room(Base):
    """部屋：物件のスキャンごとに持つ、部屋の名前と床の形。

    どの階かは、床の高さで持つ。床の段はスキャンを入れ直すと別の行になるので、指さない。
    """

    __tablename__ = "rooms"

    id: Mapped[AutoId]
    property_scan_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("property_scans.id"))
    name: Mapped[str] = mapped_column(Text)
    floor_height_m: Mapped[float] = mapped_column(Double)
    outline: Mapped[list[list[float]]] = mapped_column(JSONB)
