"""答えの根拠にする、物件の資料を読む。"""

from collections.abc import Iterator

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.chat.evidence import FilePage, HouseDocument
from app.chat.schemas import DocumentPage
from app.document_reading.page_images import PDF
from app.properties.models import Property
from app.property_documents.models import (
    PropertyDocument,
    PropertyDocumentFile,
    PropertyDocumentPage,
)


def read_documents(
    session: Session, chosen: Property, *, can_open_files: bool
) -> list[HouseDocument]:
    """資料を、書いた順に返す。本文の後ろに、添えたファイルを文章にしたものを、ページごとに並べる。

    can_open_files は、質問した人が、元のファイルを見てよいか。
    """
    documents = session.scalars(
        select(PropertyDocument)
        .options(selectinload(PropertyDocument.files).selectinload(PropertyDocumentFile.pages))
        .where(PropertyDocument.property_id == chosen.id)
        .order_by(PropertyDocument.id)
    )
    return [part for document in documents for part in _parts_of(document, can_open_files)]


def _parts_of(document: PropertyDocument, can_open_files: bool) -> Iterator[HouseDocument]:
    # 空の文書は、AI の API に断られる
    if document.body_md and document.body_md.strip():
        yield HouseDocument(id=document.id, title=document.title, body=document.body_md)
    for position, file in enumerate(document.files, 1):
        for page in file.pages:
            shown = None
            if can_open_files:
                shown = _show(file, page)
            yield HouseDocument(
                id=document.id,
                title=document.title,
                body=page.text,
                page=FilePage(
                    id=page.id, page_number=page.page_number, position=position, shown=shown
                ),
            )


def _show(file: PropertyDocumentFile, page: PropertyDocumentPage) -> DocumentPage:
    page_number = None
    if file.content_type == PDF:
        page_number = page.page_number
    return DocumentPage(page_id=page.id, file_name=file.original_name, page_number=page_number)
