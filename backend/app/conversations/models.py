from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime, ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import AutoId, Base


class Conversation(Base):
    """会話：1 つの物件について続けた、質問と答えのまとまり。

    ログインした人は何本でも持てる。内見用の URL では、1 つの URL に 1 つ。
    """

    __tablename__ = "conversations"

    id: Mapped[AutoId]
    # 持ち主は、ログインした人か、内見用の URL。どちらか片方だけが入る
    user_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id"))
    viewing_link_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("viewing_links.id"))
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
    # 質問したときの視点と、見ていたスキャン。視点は、そのスキャンの中でだけ意味がある。答えには無い
    viewpoint: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    # 質問のときに画面を囲んだ線と、囲んだ物の番号と名前。囲んでいなければ無い
    circled: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB(none_as_null=True))
    property_scan_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("property_scans.id")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
