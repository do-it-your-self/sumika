from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.database import DatabaseSession
from app.document_reading.file_reading import FileReader
from app.errors import FORBIDDEN, NOT_FOUND, UNAUTHORIZED, ErrorMessage
from app.property_documents.attachments import MAX_FILE_BYTES, attach_file, delete_content
from app.property_documents.image_response import (
    IMAGE_RESPONSES,
    respond_with_image,
    respond_with_thumbnail,
)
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
    "/property-document-files/{file_id}/thumbnail",
    operation_id="getPropertyDocumentFileThumbnail",
    response_class=Response,
    responses=IMAGE_RESPONSES,
)
def get_property_document_file_thumbnail(file: OwnFile, storage: UploadStorage) -> Response:
    """一覧に並べる、小さい絵。PDF なら、1 ページ目。"""
    return respond_with_thumbnail(storage, file)


@router.get(
    "/property-document-pages/{page_id}/image",
    operation_id="getPropertyDocumentPageImage",
    response_class=Response,
    responses=IMAGE_RESPONSES,
)
def get_property_document_page_image(page: OwnPage, storage: UploadStorage) -> Response:
    """チャットの答えの根拠にしたページの画像。添えたファイルが画像なら、その画像。"""
    return respond_with_image(storage, page.file, page.page_number)
