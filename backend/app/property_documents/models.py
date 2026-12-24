from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import AutoId, Base
from app.scans.models import StorageRoot


class PropertyDocument(Base):
    """物件の資料：Markdown の本文と、PDF や画像のまとまり。"""

    __tablename__ = "property_documents"

    id: Mapped[AutoId]
    property_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("properties.id"))
    title: Mapped[str] = mapped_column(Text)
    body_md: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    files: Mapped[list["PropertyDocumentFile"]] = relationship(
        order_by="(PropertyDocumentFile.position, PropertyDocumentFile.id)",
        cascade="all, delete-orphan",
    )


class PropertyDocumentFile(Base):
    """物件の資料のファイル：中身は保存先にあり、ここには場所だけを持つ。"""

    __tablename__ = "property_document_files"

    id: Mapped[AutoId]
    document_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("property_documents.id"))
    original_name: Mapped[str] = mapped_column(Text)
    content_type: Mapped[str]
    bytes: Mapped[int] = mapped_column(BigInteger)
    path: Mapped[str] = mapped_column(Text)
    root: Mapped[str] = mapped_column(ForeignKey("storage_roots.name"))
    position: Mapped[int]
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    storage_root: Mapped[StorageRoot] = relationship()
    pages: Mapped[list["PropertyDocumentPage"]] = relationship(
        order_by="PropertyDocumentPage.page_number",
        cascade="all, delete-orphan",
        back_populates="file",
    )


class PropertyDocumentPage(Base):
    """物件の資料のファイルの、1 ページの中身を、AI が文章にしたもの。画像のファイルは 1 ページ。"""

    __tablename__ = "property_document_pages"

    id: Mapped[AutoId]
    file_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("property_document_files.id"))
    # 1 から始まる
    page_number: Mapped[int]
    # Markdown
    text: Mapped[str] = mapped_column(Text)

    file: Mapped[PropertyDocumentFile] = relationship(back_populates="pages")
