from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime, ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import AutoId, Base


class Conversation(Base):
    """会話：1 人が、1 つの物件について続けた、質問と答えのまとまり。"""

    __tablename__ = "conversations"

    id: Mapped[AutoId]
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    property_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("properties.id"))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    messages: Mapped[list["Message"]] = relationship(order_by="Message.id")


class Message(Base):
    """メッセージ：質問か、答え。"""

    __tablename__ = "messages"

    id: Mapped[AutoId]
    conversation_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("conversations.id"))
    # user（質問）か assistant（答え）
    role: Mapped[str]
    body: Mapped[str] = mapped_column(Text)
    # 答えの段落と、段落ごとの根拠。資料が消されても読み返せるように、根拠の名前も持つ。質問には無い
    paragraphs: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB(none_as_null=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
