from collections import defaultdict

from fastapi import APIRouter, HTTPException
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
from app.inquiries.models import Inquiry, InquiryMessage
from app.inquiries.schemas import InquiryMessageDetail, InquiryRoom, NewInquiryMessage
from app.inquiries.sending import add_message, send_inquiry
from app.properties.models import Property
from app.property_documents.ownership import OwnProperty
from app.viewing.record_owner import CurrentRecordOwner
from app.viewing.viewable_properties import ViewableProperty

# 内見している人が、問い合わせて、返信を読むためのもの
viewing_router = APIRouter(prefix="/properties", responses=UNAUTHORIZED | NOT_FOUND)
# 物件を持つ会社の担当者が、読んで返信するためのもの
company_router = APIRouter(prefix="/companies/me", responses=UNAUTHORIZED | FORBIDDEN | NOT_FOUND)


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
    "/{property_id}/inquiry-messages", operation_id="sendInquiryMessage", status_code=201
)
def send_inquiry_message(
    new: NewInquiryMessage,
    chosen: ViewableProperty,
    owner: CurrentRecordOwner,
    session: DatabaseSession,
) -> InquiryMessageDetail:
    """担当者に問い合わせる。2 回目からは、同じ問い合わせの続きになる。"""
    return InquiryMessageDetail.model_validate(send_inquiry(session, chosen, owner, new.body))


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
    responses={409: {"model": ErrorMessage, "description": "内見用の URL が無効"}},
)
def reply_to_inquiry(
    new: NewInquiryMessage, own_property: OwnProperty, session: DatabaseSession
) -> InquiryMessageDetail:
    """物件の問い合わせに返信する。まだ返信していない人がいれば、その中で最後に送った人に届ける。"""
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
    return InquiryMessageDetail.model_validate(add_message(session, addressee, "company", new.body))
