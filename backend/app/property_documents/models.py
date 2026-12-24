from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import AutoId, Base


class PropertyDocument(Base):
    """物件の資料：Markdown で書いた、設計の理由など。"""

    __tablename__ = "property_documents"

    id: Mapped[AutoId]
    property_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("properties.id"))
    title: Mapped[str] = mapped_column(Text)
    body_md: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
