from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.database import DatabaseSession
from app.document_reading.file_reading import FileReader
from app.document_reading.page_images import render_page
from app.errors import FORBIDDEN, NOT_FOUND, UNAUTHORIZED, ErrorMessage
from app.property_documents.attachments import MAX_FILE_BYTES, attach_file, delete_content
from app.property_documents.models import PropertyDocument
from app.property_documents.ownership import OwnDocument, OwnFile, OwnPage, OwnProperty
from app.property_documents.schemas import DocumentDetail, DocumentFileDetail, DocumentText
from app.uploads.storage import UploadStorage

# 不動産会社が、自分の物件の資料を扱うためのもの
router = APIRouter(prefix="/companies/me", responses=UNAUTHORIZED | FORBIDDEN | NOT_FOUND)


@router.get("/properties/{property_id}/documents", operation_id="listPropertyDocuments")
def list_property_documents(
    own_property: OwnProperty, session: DatabaseSession
) -> list[DocumentDetail]:
    """物件の資料を、書いた順に返す。"""
    documents = session.scalars(
        select(PropertyDocument)
        .options(selectinload(PropertyDocument.files))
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
def delete_property_document(
    document: OwnDocument, session: DatabaseSession, storage: UploadStorage
) -> None:
    """資料を、添えたファイルと一緒に消す。"""
    for file in document.files:
        delete_content(storage, file)
    session.delete(document)
    session.commit()


@router.post(
    "/property-documents/{document_id}/files",
    operation_id="attachPropertyDocumentFile",
    status_code=201,
    # ログインを確かめる前に本文を受け取るので、ログインしていない人が送れる大きさも、これで決まる。
    # 名前などの分だけ、ファイルの上限より大きくする
    max_body_size=MAX_FILE_BYTES + 100_000,
    responses={
        413: {"model": ErrorMessage, "description": "ファイルが大きすぎる"},
        415: {"model": ErrorMessage, "description": "PDF でも画像でもない"},
    },
)
def attach_property_document_file(
    file: UploadFile,
    document: OwnDocument,
    session: DatabaseSession,
    storage: UploadStorage,
    reader: Annotated[FileReader, Depends()],
    after_response: BackgroundTasks,
) -> DocumentFileDetail:
    """資料に、PDF か画像を 1 つ添える。

    中身は、チャットの答えに使えるように、返事をしたあとで文章にする。
    """
    attached = attach_file(session, storage, document, file)
    after_response.add_task(reader.read, attached.id)
    return DocumentFileDetail.model_validate(attached)


@router.delete(
    "/property-document-files/{file_id}",
    operation_id="deletePropertyDocumentFile",
    status_code=204,
)
def delete_property_document_file(
    file: OwnFile, session: DatabaseSession, storage: UploadStorage
) -> None:
    delete_content(storage, file)
    session.delete(file)
    session.commit()


@router.get(
    "/property-document-pages/{page_id}/image",
    operation_id="getPropertyDocumentPageImage",
    response_class=Response,
    responses={
        200: {"content": {"image/jpeg": {"schema": {"type": "string", "format": "binary"}}}},
        501: {"model": ErrorMessage, "description": "ファイルが、ほかの保存先にある"},
    },
)
def get_property_document_page_image(page: OwnPage, storage: UploadStorage) -> Response:
    """チャットの答えの根拠にしたページの画像。添えたファイルが画像なら、その画像。"""
    file = page.file
    if file.storage_root.location != storage.location:
        raise HTTPException(501, "このファイルは、ほかの保存先にあるので返せません")
    image = render_page(storage.read(file.path), file.content_type, page.page_number)
    # ブラウザーに残すと、ログアウトしたあとにも見えてしまう
    return Response(image.jpeg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})
