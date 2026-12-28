from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import AutoId, Base


class ViewingLink(Base):
    """内見用の URL：1 つの物件に何本でも発行できる。期限は無い。"""

    __tablename__ = "viewing_links"

    id: Mapped[AutoId]
    property_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("properties.id"))
    # URL に入れる、推測できない文字列
    token: Mapped[str] = mapped_column(Text, unique=True)
    # 会社があとから見て相手に伝えるので、ハッシュにせず、そのまま持つ
    password: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # 無効にした日時。使える間は、空
    disabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
