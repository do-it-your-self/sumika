from collections import defaultdict
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.companies.current_company import CurrentCompany
from app.database import DatabaseSession
from app.errors import FORBIDDEN, NOT_FOUND, UNAUTHORIZED, ErrorMessage
from app.inquiries.addressee import (
    can_be_read,
    choose_addressee,
    find_unanswered,
    latest_received,
)
from app.inquiries.attachment_access import (
    QuotedMemoOfCompany,
    find_own_file,
    find_received_file,
    send_file,
)
from app.inquiries.attachments import (
    MAX_MESSAGE_BYTES,
    find_quoted_memos,
    forget_files,
    save_files,
)
from app.inquiries.models import Inquiry, InquiryMessage
from app.inquiries.schemas import InquiryMessageDetail, InquiryRoom
from app.inquiries.sending import add_message, clean_body, send_inquiry
from app.memos.pictures import (
    PICTURE_RESPONSES,
    send_edited_picture,
    send_note_image,
    send_picture,
)
from app.properties.models import Property
from app.property_documents.ownership import OwnProperty
from app.uploads.storage import UploadStorage
from app.viewing.record_owner import CurrentRecordOwner
from app.viewing.viewable_properties import ViewableProperty

# 内見している人が、問い合わせて、返信を読むためのもの
viewing_router = APIRouter(prefix="/properties", responses=UNAUTHORIZED | NOT_FOUND)
# 物件を持つ会社の担当者が、読んで返信するためのもの
company_router = APIRouter(prefix="/companies/me", responses=UNAUTHORIZED | FORBIDDEN | NOT_FOUND)

MessageBody = Annotated[str, Form(description="送る文。ファイルかメモを添えるなら、空でもよい")]
AttachedFiles = Annotated[list[UploadFile], File(description="添える PDF か画像")]
QuotedMemoIds = Annotated[list[int], Form(description="引用する、この物件に自分が書いたメモ")]

ATTACHMENT_ERRORS: dict[int | str, dict[str, Any]] = {
    413: {"model": ErrorMessage, "description": "ファイルが大きすぎるか、多すぎる"},
    415: {"model": ErrorMessage, "description": "PDF でも画像でもない"},
}
BINARY = {"schema": {"type": "string", "format": "binary"}}
FILE_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {"content": {"application/pdf": BINARY, "image/*": BINARY}}
}


@viewing_router.get("/{property_id}/inquiry-messages", operation_id="listOwnInquiryMessages")
def list_own_inquiry_messages(
    chosen: ViewableProperty, owner: CurrentRecordOwner, session: DatabaseSession
) -> list[InquiryMessageDetail]:
    """自分の問い合わせと、担当者の返信を、古い順に返す。"""
    messages = session.scalars(
        select(InquiryMessage)
        .join(Inquiry, InquiryMessage.inquiry_id == Inquiry.id)
        .where(owner.owns(Inquiry), Inquiry.property_id == chosen.id)
        .order_by(InquiryMessage.id)
    )
    return [InquiryMessageDetail.model_validate(message) for message in messages]


@viewing_router.post(
    "/{property_id}/inquiry-messages",
    operation_id="sendInquiryMessage",
    status_code=201,
    # ログインを確かめる前に本文を受け取るので、ログインしていない人が送れる大きさも、これで決まる
    max_body_size=MAX_MESSAGE_BYTES,
    responses=ATTACHMENT_ERRORS,
)
def send_inquiry_message(
    chosen: ViewableProperty,
    owner: CurrentRecordOwner,
    session: DatabaseSession,
    storage: UploadStorage,
    body: MessageBody = "",
    files: AttachedFiles = [],  # noqa: B006
    memo_ids: QuotedMemoIds = [],  # noqa: B006
) -> InquiryMessageDetail:
    """担当者に問い合わせる。2 回目からは、同じ問い合わせの続きになる。"""
    text = clean_body(body, bool(files or memo_ids))
    memos = find_quoted_memos(session, owner, chosen, memo_ids)
    saved = save_files(session, storage, chosen.id, files)
    try:
        message = send_inquiry(session, chosen, owner, text, saved, memos)
    except Exception:
        forget_files(storage, saved)
        raise
    return InquiryMessageDetail.model_validate(message)


@viewing_router.get(
    "/{property_id}/inquiry-files/{file_id}",
    operation_id="getOwnInquiryFile",
    response_class=Response,
    responses=FILE_RESPONSES,
)
def get_own_inquiry_file(
    file_id: int,
    chosen: ViewableProperty,
    owner: CurrentRecordOwner,
    session: DatabaseSession,
    storage: UploadStorage,
) -> Response:
    """自分の問い合わせか、担当者の返信に添えたファイル。"""
    return send_file(find_own_file(session, owner, chosen, file_id), storage)


@company_router.get("/inquiry-rooms", operation_id="listInquiryRooms")
def list_inquiry_rooms(company: CurrentCompany, session: DatabaseSession) -> list[InquiryRoom]:
    """問い合わせが届いた物件ごとに、やり取りを返す。最後に文が届いた物件から並べる。"""
    rows = session.execute(
        select(Inquiry, Property.name)
        .join(Property, Inquiry.property_id == Property.id)
        .options(selectinload(Inquiry.messages), selectinload(Inquiry.viewing_link))
        .where(Property.company_id == company.id)
    )
    names: dict[int, str] = {}
    inquiries: dict[int, list[Inquiry]] = defaultdict(list)
    for inquiry, name in rows:
        names[inquiry.property_id] = name
        inquiries[inquiry.property_id].append(inquiry)
    newest_first = sorted(
        inquiries, key=lambda property_id: latest_received(inquiries[property_id]), reverse=True
    )
    return [
        _describe_room(property_id, names[property_id], inquiries[property_id])
        for property_id in newest_first
    ]


def _describe_room(property_id: int, name: str, inquiries: list[Inquiry]) -> InquiryRoom:
    messages = sorted(
        (message for inquiry in inquiries for message in inquiry.messages),
        key=lambda message: message.id,
    )
    return InquiryRoom(
        property_id=property_id,
        property_name=name,
        messages=[InquiryMessageDetail.model_validate(message) for message in messages],
        unanswered_count=len(find_unanswered(inquiries)),
        can_reply=any(can_be_read(inquiry) for inquiry in inquiries),
    )


@company_router.post(
    "/properties/{property_id}/inquiry-replies",
    operation_id="replyToInquiry",
    status_code=201,
    max_body_size=MAX_MESSAGE_BYTES,
    responses=ATTACHMENT_ERRORS
    | {409: {"model": ErrorMessage, "description": "内見用の URL が無効"}},
)
def reply_to_inquiry(
    own_property: OwnProperty,
    session: DatabaseSession,
    storage: UploadStorage,
    body: MessageBody = "",
    files: AttachedFiles = [],  # noqa: B006
) -> InquiryMessageDetail:
    """物件の問い合わせに返信する。まだ返信していない人がいれば、その中で最後に送った人に届ける。"""
    text = clean_body(body, bool(files))
    inquiries = session.scalars(
        select(Inquiry)
        .options(selectinload(Inquiry.messages), selectinload(Inquiry.viewing_link))
        .where(Inquiry.property_id == own_property.id)
    ).all()
    if not inquiries:
        raise HTTPException(404, "問い合わせが見つかりません")
    addressee = choose_addressee(inquiries)
    if addressee is None:
        # 送れたように見えて、相手に届かないことを防ぐ
        raise HTTPException(409, "内見用の URL が無効なので、返信しても相手は読めません")
    saved = save_files(session, storage, own_property.id, files)
    try:
        message = add_message(session, addressee, "company", text, saved)
    except Exception:
        forget_files(storage, saved)
        raise
    return InquiryMessageDetail.model_validate(message)


@company_router.get(
    "/inquiry-files/{file_id}",
    operation_id="getInquiryFile",
    response_class=Response,
    responses=FILE_RESPONSES,
)
def get_inquiry_file(
    file_id: int, company: CurrentCompany, session: DatabaseSession, storage: UploadStorage
) -> Response:
    """会社の物件に届いた問い合わせか、その返信に添えたファイル。"""
    return send_file(find_received_file(session, company.id, file_id), storage)


@company_router.get(
    "/quoted-memos/{memo_id}/thumbnail",
    operation_id="getQuotedMemoThumbnail",
    response_class=Response,
    responses=PICTURE_RESPONSES,
)
def get_quoted_memo_thumbnail(memo: QuotedMemoOfCompany, storage: UploadStorage) -> Response:
    """問い合わせに引用されたメモの、書いたときの画面。"""
    return send_picture(memo, memo.thumbnail_path, storage)


@company_router.get(
    "/quoted-memos/{memo_id}/pictures/{version}",
    operation_id="getQuotedMemoPicture",
    response_class=Response,
    responses=PICTURE_RESPONSES,
)
def get_quoted_memo_picture(
    version: Literal["original", "edited"], memo: QuotedMemoOfCompany, storage: UploadStorage
) -> Response:
    """引用されたメモの、AI で変える前（original）か、変えた後（edited）の画像。"""
    return send_edited_picture(memo, version, storage)


@company_router.get(
    "/quoted-memos/{memo_id}/images/{image_id}",
    operation_id="getQuotedMemoImage",
    response_class=Response,
    responses=PICTURE_RESPONSES,
)
def get_quoted_memo_image(
    image_id: UUID, memo: QuotedMemoOfCompany, storage: UploadStorage
) -> Response:
    """引用されたメモの、ノートに貼った画像。"""
    return send_note_image(memo, image_id, storage)
