"""問い合わせと返信を残す。"""

from datetime import UTC, datetime
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.inquiries.models import Inquiry, InquiryMessage, InquiryMessageFile
from app.memos.models import Memo
from app.properties.models import Property
from app.users.models import User
from app.viewing.record_owner import RecordOwner
from app.viewing_links.models import ViewingLink


def send_inquiry(
    session: Session,
    chosen: Property,
    owner: RecordOwner,
    body: str,
    files: list[InquiryMessageFile],
    memos: list[Memo],
) -> InquiryMessage:
    """最初の文なら、問い合わせを新しく作る。"""
    _wait_for_turn(session, owner)
    inquiry = session.scalar(
        select(Inquiry).where(owner.owns(Inquiry), Inquiry.property_id == chosen.id)
    )
    if inquiry is None:
        inquiry = Inquiry(
            user_id=owner.user_id,
            viewing_link_id=owner.viewing_link_id,
            property_id=chosen.id,
            started_at=datetime.now(UTC),
        )
        session.add(inquiry)
        session.flush()
    return add_message(session, inquiry, "viewer", body, files, memos)


def add_message(
    session: Session,
    inquiry: Inquiry,
    sender: Literal["viewer", "company"],
    body: str,
    files: list[InquiryMessageFile],
    memos: list[Memo] | None = None,
) -> InquiryMessage:
    message = InquiryMessage(
        inquiry_id=inquiry.id,
        sender=sender,
        body=body,
        created_at=datetime.now(UTC),
        files=files,
        memos=memos or [],
    )
    session.add(message)
    session.commit()
    return message


def _wait_for_turn(session: Session, owner: RecordOwner) -> None:
    """同じ持ち主が同時に最初の文を送っても、問い合わせが 2 件にならないように、順に残す。"""
    if owner.viewing_link_id is not None:
        session.get_one(ViewingLink, owner.viewing_link_id, with_for_update=True)
    else:
        session.get_one(User, owner.user_id, with_for_update=True)


MAX_BODY_LENGTH = 2000


def clean_body(body: str, has_attachments: bool) -> str:
    """前後の空白を除いた文。ファイルかメモを添えるなら、文は無くてもよい。

    フォームで送ると、ブラウザーが改行を \\r\\n にするので、\\n にそろえる。
    """
    text = body.replace("\r\n", "\n").strip()
    if len(text) > MAX_BODY_LENGTH:
        raise HTTPException(422, f"文は {MAX_BODY_LENGTH} 文字までにしてください")
    if not text and not has_attachments:
        raise HTTPException(422, "文を書くか、ファイルかメモを添えてください")
    return text
