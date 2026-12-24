from datetime import UTC, datetime

from fastapi import APIRouter
from sqlalchemy import select

from app.database import DatabaseSession
from app.errors import FORBIDDEN, NOT_FOUND, UNAUTHORIZED
from app.property_documents.models import PropertyDocument
from app.property_documents.ownership import OwnDocument, OwnProperty
from app.property_documents.schemas import DocumentDetail, DocumentText

# 不動産会社が、自分の物件の資料を扱うためのもの
router = APIRouter(prefix="/companies/me", responses=UNAUTHORIZED | FORBIDDEN | NOT_FOUND)


@router.get("/properties/{property_id}/documents", operation_id="listPropertyDocuments")
def list_property_documents(
    own_property: OwnProperty, session: DatabaseSession
) -> list[DocumentDetail]:
    """物件の資料を、書いた順に返す。"""
    documents = session.scalars(
        select(PropertyDocument)
        .where(PropertyDocument.property_id == own_property.id)
        .order_by(PropertyDocument.id)
    )
    return [DocumentDetail.model_validate(row) for row in documents]


@router.post(
    "/properties/{property_id}/documents",
    operation_id="createPropertyDocument",
    status_code=201,
)
def create_property_document(
    text: DocumentText, own_property: OwnProperty, session: DatabaseSession
) -> DocumentDetail:
    now = datetime.now(UTC)
    document = PropertyDocument(
        property_id=own_property.id, created_at=now, updated_at=now, **text.model_dump()
    )
    session.add(document)
    session.commit()
    return DocumentDetail.model_validate(document)


@router.put("/property-documents/{document_id}", operation_id="updatePropertyDocument")
def update_property_document(
    text: DocumentText, document: OwnDocument, session: DatabaseSession
) -> DocumentDetail:
    document.title = text.title
    document.body_md = text.body_md
    document.updated_at = datetime.now(UTC)
    session.commit()
    return DocumentDetail.model_validate(document)


@router.delete(
    "/property-documents/{document_id}", operation_id="deletePropertyDocument", status_code=204
)
def delete_property_document(document: OwnDocument, session: DatabaseSession) -> None:
    session.delete(document)
    session.commit()
