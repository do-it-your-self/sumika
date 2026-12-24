"""答えの根拠にする、物件の資料を読む。"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.chat.evidence import HouseDocument
from app.properties.models import Property
from app.property_documents.models import PropertyDocument


def read_documents(session: Session, chosen: Property) -> list[HouseDocument]:
    """本文のある資料を、書いた順に返す。添えたファイルの中身は使わない。"""
    documents = session.scalars(
        select(PropertyDocument)
        .where(PropertyDocument.property_id == chosen.id)
        .order_by(PropertyDocument.id)
    )
    return [
        HouseDocument(id=document.id, title=document.title, body=document.body_md)
        for document in documents
        # 空の文書は、AI の API に断られる
        if document.body_md and document.body_md.strip()
    ]
