"""だれが、問い合わせに添えたファイルと、引用したメモを読めるか。

内見している人は、自分の問い合わせに添えたファイルだけを読む。引用したメモは、自分のメモとして読む。
会社は、自分の物件に届いた問い合わせと返信のファイルと、引用されたメモを読む。
"""

from typing import Annotated

from fastapi import Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.companies.current_company import CurrentCompany
from app.database import DatabaseSession
from app.inquiries.models import Inquiry, InquiryMessage, InquiryMessageFile, inquiry_message_memos
from app.memos.models import Memo
from app.properties.models import Property
from app.uploads.storage import LocalFolder, S3Bucket
from app.viewing.record_owner import RecordOwner


def find_own_file(
    session: Session, owner: RecordOwner, chosen: Property, file_id: int
) -> InquiryMessageFile:
    file = session.scalar(
        select(InquiryMessageFile)
        .join(InquiryMessage, InquiryMessageFile.message_id == InquiryMessage.id)
        .join(Inquiry, InquiryMessage.inquiry_id == Inquiry.id)
        .where(
            InquiryMessageFile.id == file_id,
            owner.owns(Inquiry),
            Inquiry.property_id == chosen.id,
        )
    )
    if file is None:
        raise HTTPException(404, "ファイルが見つかりません")
    return file


def find_received_file(session: Session, company_id: int, file_id: int) -> InquiryMessageFile:
    file = session.scalar(
        select(InquiryMessageFile)
        .join(InquiryMessage, InquiryMessageFile.message_id == InquiryMessage.id)
        .join(Inquiry, InquiryMessage.inquiry_id == Inquiry.id)
        .join(Property, Inquiry.property_id == Property.id)
        .where(InquiryMessageFile.id == file_id, Property.company_id == company_id)
    )
    if file is None:
        raise HTTPException(404, "ファイルが見つかりません")
    return file


def send_file(file: InquiryMessageFile, storage: LocalFolder | S3Bucket) -> Response:
    if file.root != storage.location:
        raise HTTPException(404, "ファイルが、今の保存先にありません")
    return Response(
        storage.read(file.path),
        media_type=file.content_type,
        # ブラウザーに残すと、ログアウトしたあとにも見えてしまう
        headers={"Cache-Control": "no-store"},
    )


def find_quoted_memo(memo_id: int, company: CurrentCompany, session: DatabaseSession) -> Memo:
    memo = session.scalar(
        select(Memo)
        .join(inquiry_message_memos, inquiry_message_memos.c.memo_id == Memo.id)
        .join(InquiryMessage, inquiry_message_memos.c.message_id == InquiryMessage.id)
        .join(Inquiry, InquiryMessage.inquiry_id == Inquiry.id)
        .join(Property, Inquiry.property_id == Property.id)
        .where(Memo.id == memo_id, Property.company_id == company.id)
        .limit(1)
    )
    if memo is None:
        # 引用されていないメモがあることは知らせない
        raise HTTPException(404, "メモが見つかりません")
    return memo


# パスの {memo_id} が指す、会社の物件の問い合わせに引用されたメモ。無ければ 404 を返す
QuotedMemoOfCompany = Annotated[Memo, Depends(find_quoted_memo)]
