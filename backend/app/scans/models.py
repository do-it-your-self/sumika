from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.companies.models import Company
from app.database import AutoId, Base


class Scan(Base):
    """スキャン：1 回のスキャン。"""

    __tablename__ = "scans"

    id: Mapped[AutoId]
    entity_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("entities.id"))
    # 最初に物件に付けた会社。まだどの会社のものでもなければ null
    company_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey(Company.id))
    key: Mapped[str] = mapped_column(unique=True)
    room_key: Mapped[str | None]
    name: Mapped[str] = mapped_column(Text)
    frame: Mapped[str] = mapped_column(Text)
    units: Mapped[str]
    colmap_to_viewer: Mapped[list[list[float]]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class StorageRoot(Base):
    """保存先：ファイルを置く場所の根。置き場所を移すときは、この行だけを書き換える。"""

    __tablename__ = "storage_roots"

    name: Mapped[str] = mapped_column(primary_key=True)
    storage: Mapped[str]
    location: Mapped[str] = mapped_column(Text)


class FileRef(Base):
    """ファイル：スキャンのファイル 1 つ。場所は、保存先とその下のパスで持つ。"""

    __tablename__ = "file_refs"

    id: Mapped[AutoId]
    scan_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("scans.id"))
    role: Mapped[str]
    root: Mapped[str] = mapped_column(ForeignKey("storage_roots.name"))
    path: Mapped[str] = mapped_column(Text)
    bytes: Mapped[int | None] = mapped_column(BigInteger)
    sha256: Mapped[str | None]

    storage_root: Mapped[StorageRoot] = relationship()
