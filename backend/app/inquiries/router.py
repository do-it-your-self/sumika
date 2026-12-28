from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.companies.current_company import CurrentCompany
from app.database import DatabaseSession
from app.errors import FORBIDDEN, NOT_FOUND, UNAUTHORIZED, ErrorMessage
from app.inquiries.models import Inquiry, InquiryMessage
from app.inquiries.schemas import InquiryDetail, InquiryMessageDetail, NewInquiryMessage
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


@company_router.get("/properties/{property_id}/inquiries", operation_id="listInquiries")
def list_inquiries(own_property: OwnProperty, session: DatabaseSession) -> list[InquiryDetail]:
    """物件に届いた問い合わせを、最後に文が届いた順に返す。無効にした URL のものも入る。"""
    last_received = (
        select(func.max(InquiryMessage.id))
        .where(InquiryMessage.inquiry_id == Inquiry.id, InquiryMessage.sender == "viewer")
        .scalar_subquery()
    )
    inquiries = session.scalars(
        select(Inquiry)
        .options(selectinload(Inquiry.messages), selectinload(Inquiry.viewing_link))
        .where(Inquiry.property_id == own_property.id)
        .order_by(last_received.desc())
    )
    return [InquiryDetail.model_validate(inquiry) for inquiry in inquiries]


def find_own_inquiry(inquiry_id: int, company: CurrentCompany, session: DatabaseSession) -> Inquiry:
    found = session.scalar(
        select(Inquiry)
        .join(Property, Inquiry.property_id == Property.id)
        .where(Inquiry.id == inquiry_id, Property.company_id == company.id)
    )
    if found is None:
        raise HTTPException(404, "問い合わせが見つかりません")
    return found


@company_router.post(
    "/inquiries/{inquiry_id}/replies",
    operation_id="replyToInquiry",
    status_code=201,
    responses={409: {"model": ErrorMessage, "description": "内見用の URL が無効"}},
)
def reply_to_inquiry(
    new: NewInquiryMessage,
    inquiry: Annotated[Inquiry, Depends(find_own_inquiry)],
    session: DatabaseSession,
) -> InquiryMessageDetail:
    """問い合わせに返信する。"""
    link = inquiry.viewing_link
    if link is not None and link.disabled_at is not None:
        # 送れたように見えて、相手に届かないことを防ぐ
        raise HTTPException(409, "内見用の URL が無効なので、返信しても相手は読めません")
    return InquiryMessageDetail.model_validate(add_message(session, inquiry, "company", new.body))
