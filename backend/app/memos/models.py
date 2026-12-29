from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime, ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import AutoId, Base
from app.objects.models import SceneObject


class Memo(Base):
    """内見のメモ：書いた人か、同じ内見用の URL から開いた人だけが見られる。

    サムネイル、AI で変えた画像、ノートに貼った画像の中身は、保存先にある。
    """

    __tablename__ = "memos"

    id: Mapped[AutoId]
    # 持ち主は、ログインした人か、内見用の URL。どちらか片方だけが入る
    user_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id"))
    viewing_link_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("viewing_links.id"))
    property_scan_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("property_scans.id"))
    object_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("objects.id"))
    strokes: Mapped[list[list[list[float]]]] = mapped_column(JSONB)
    text: Mapped[str] = mapped_column(Text, server_default="")
    note_strokes: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
    # ノートに貼った画像。置き場所と、保存先のパス
    images: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
    anchor: Mapped[list[float]] = mapped_column(JSONB)
    viewpoint: Mapped[dict[str, Any]] = mapped_column(JSONB)
    thumbnail_path: Mapped[str] = mapped_column(Text)
    # AI で変えた画像を残したメモにだけ、両方が入る
    original_picture_path: Mapped[str | None] = mapped_column(Text)
    edited_picture_path: Mapped[str | None] = mapped_column(Text)
    root: Mapped[str] = mapped_column(ForeignKey("storage_roots.name"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    object: Mapped[SceneObject | None] = relationship()

    @property
    def has_edited_picture(self) -> bool:
        return self.edited_picture_path is not None
