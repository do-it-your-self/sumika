from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class SecurityNoteText(Base):
    """防犯の指摘の文：AI が書いた文と、もとにした根拠。根拠が変わったら、書き直す。"""

    __tablename__ = "security_note_texts"

    opening_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("openings.id"), primary_key=True, autoincrement=False
    )
    basis: Mapped[str] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
