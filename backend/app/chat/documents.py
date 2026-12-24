"""答えの根拠にする、物件の資料を読む。"""

from collections.abc import Iterator

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.chat.evidence import FilePage, HouseDocument
from app.properties.models import Property
from app.property_documents.models import PropertyDocument, PropertyDocumentFile


def read_documents(session: Session, chosen: Property) -> list[HouseDocument]:
    """資料を、書いた順に返す。本文の後ろに、添えたファイルを文章にしたものを、ページごとに並べる。"""
    documents = session.scalars(
        select(PropertyDocument)
        .options(selectinload(PropertyDocument.files).selectinload(PropertyDocumentFile.pages))
        .where(PropertyDocument.property_id == chosen.id)
        .order_by(PropertyDocument.id)
    )
    return [part for document in documents for part in _parts_of(document)]


def _parts_of(document: PropertyDocument) -> Iterator[HouseDocument]:
    # 空の文書は、AI の API に断られる
    if document.body_md and document.body_md.strip():
        yield HouseDocument(id=document.id, title=document.title, body=document.body_md)
    for position, file in enumerate(document.files, 1):
        for page in file.pages:
            yield HouseDocument(
                id=document.id,
                title=document.title,
                body=page.text,
                page=FilePage(id=page.id, page_number=page.page_number, position=position),
            )
