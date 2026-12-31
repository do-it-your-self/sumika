from datetime import datetime

from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Identity, Table, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import AutoId, Base
from app.memos.models import Memo
from app.scans.models import StorageRoot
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


# 文に引用したメモ。メモを消したら、引用も消える
inquiry_message_memos = Table(
    "inquiry_message_memos",
    Base.metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("message_id", BigInteger, ForeignKey("inquiry_messages.id"), nullable=False),
    Column("memo_id", BigInteger, ForeignKey("memos.id", ondelete="CASCADE"), nullable=False),
)


class InquiryMessage(Base):
    """問い合わせの文か、担当者の返信。"""

    __tablename__ = "inquiry_messages"

    id: Mapped[AutoId]
    inquiry_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("inquiries.id"))
    # viewer（内見している人）か company（担当者）
    sender: Mapped[str]
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    files: Mapped[list["InquiryMessageFile"]] = relationship(order_by="InquiryMessageFile.id")
    memos: Mapped[list[Memo]] = relationship(
        secondary=inquiry_message_memos, order_by=inquiry_message_memos.c.id
    )


class InquiryMessageFile(Base):
    """文に添えたファイル：中身は保存先にあり、ここには場所だけを持つ。"""

    __tablename__ = "inquiry_message_files"

    id: Mapped[AutoId]
    message_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("inquiry_messages.id"))
    original_name: Mapped[str] = mapped_column(Text)
    content_type: Mapped[str]
    bytes: Mapped[int] = mapped_column(BigInteger)
    path: Mapped[str] = mapped_column(Text)
    root: Mapped[str] = mapped_column(ForeignKey("storage_roots.name"))

    storage_root: Mapped[StorageRoot] = relationship()
