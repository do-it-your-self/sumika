from typing import Annotated

from fastapi import APIRouter, Query

from app.conversations.models import Message
from app.conversations.own_messages import select_own_messages
from app.conversations.schemas import AnswerMessage, ChatMessagePage, QuestionMessage
from app.database import DatabaseSession
from app.errors import NOT_FOUND, UNAUTHORIZED
from app.viewing.record_owner import CurrentRecordOwner
from app.viewing.viewable_properties import ViewableProperty

router = APIRouter(responses=UNAUTHORIZED | NOT_FOUND)

# 一度に読む数
PAGE_SIZE = 5


@router.get("/properties/{property_id}/chat-messages", operation_id="listChatMessages")
def list_chat_messages(
    chosen: ViewableProperty,
    owner: CurrentRecordOwner,
    session: DatabaseSession,
    before: Annotated[
        int | None, Query(description="この ID より前のものを返す。無ければ、一番新しいものから")
    ] = None,
) -> ChatMessagePage:
    """この物件についての、自分の質問と答え。新しいほうから決まった数だけを返す。"""
    query = select_own_messages(owner, chosen.id)
    if before is not None:
        query = query.where(Message.id < before)
    # 1 つ多く読んで、前があるかを調べる
    newest = session.scalars(query.limit(PAGE_SIZE + 1)).all()
    return ChatMessagePage(
        messages=[_describe(message) for message in reversed(newest[:PAGE_SIZE])],
        has_earlier=len(newest) > PAGE_SIZE,
    )


def _describe(message: Message) -> QuestionMessage | AnswerMessage:
    if message.role == "assistant":
        return AnswerMessage.model_validate(message)
    return QuestionMessage.model_validate(message)
