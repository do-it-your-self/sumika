from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import AutoId, Base
from app.viewing_links.models import ViewingLink


class Inquiry(Base):
    """問い合わせ：1 つの物件について、内見している人と担当者が続けたやり取り。

    1 つの物件につき、持ち主ごとに 1 件だけ作り、続きは同じ問い合わせに足す。
    """

    __tablename__ = "inquiries"

    id: Mapped[AutoId]
    # 持ち主は、ログインした人か、内見用の URL。どちらか片方だけが入る
    user_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id"))
    viewing_link_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("viewing_links.id"))
    property_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("properties.id"))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    viewing_link: Mapped[ViewingLink | None] = relationship()
    messages: Mapped[list["InquiryMessage"]] = relationship(order_by="InquiryMessage.id")


class InquiryMessage(Base):
    """問い合わせの文か、担当者の返信。"""

    __tablename__ = "inquiry_messages"

    id: Mapped[AutoId]
    inquiry_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("inquiries.id"))
    # viewer（内見している人）か company（担当者）
    sender: Mapped[str]
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
