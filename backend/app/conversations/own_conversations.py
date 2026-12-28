"""だれが、どの会話を読めるか。

自分の会話だけを扱う。答えには物件の資料や家の寸法が入るので、物件を見られなくなったら、
その物件の会話も読めない。会話があったことだけが分かる。もう一度見られるようになれば、また読める。
"""

from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import Select, select

from app.companies.models import Company
from app.conversations.models import Conversation
from app.database import DatabaseSession
from app.properties.models import Property
from app.viewing.record_owner import CurrentRecordOwner
from app.viewing.viewable_properties import is_viewable_by
from app.viewing.viewer import CurrentViewer


def select_own_conversations(
    owner: CurrentRecordOwner, viewer: CurrentViewer
) -> Select[tuple[Conversation, Property, bool]]:
    return (
        select(Conversation, Property, is_viewable_by(viewer))
        .join(Property, Conversation.property_id == Property.id)
        .join(Company, Property.company_id == Company.id)
        .where(owner.owns(Conversation))
    )


# 内見している人の会話を、物件と、中身を読めるかどうかと一緒に読む問い合わせ
OwnConversations = Annotated[
    Select[tuple[Conversation, Property, bool]], Depends(select_own_conversations)
]


def find_readable_conversation(
    conversation_id: int, own: OwnConversations, session: DatabaseSession
) -> tuple[Conversation, Property]:
    found = session.execute(own.where(Conversation.id == conversation_id)).one_or_none()
    if found is None:
        # ほかの人の会話があることは知らせない
        raise HTTPException(404, "この会話は見つかりません")
    conversation, chosen, is_readable = found
    if not is_readable:
        raise HTTPException(404, "物件の掲載が終わったため、この会話は読めません")
    return conversation, chosen


# パスの {conversation_id} が指す会話と、その物件。読めなければ 404 を返す
ReadableConversation = Annotated[tuple[Conversation, Property], Depends(find_readable_conversation)]
