from fastapi import APIRouter
from sqlalchemy import select

from app.conversations.models import Conversation, Message
from app.conversations.own_conversations import OwnConversations, ReadableConversation
from app.conversations.schemas import ConversationDetail, ConversationSummary
from app.database import DatabaseSession
from app.errors import NOT_FOUND, UNAUTHORIZED

router = APIRouter(prefix="/conversations", responses=UNAUTHORIZED)


@router.get("", operation_id="listConversations")
def list_conversations(
    own: OwnConversations, session: DatabaseSession
) -> list[ConversationSummary]:
    """自分の会話を、新しく始めた順に返す。"""
    first_question = (
        select(Message.body)
        .where(Message.conversation_id == Conversation.id)
        .order_by(Message.id)
        .limit(1)
        .scalar_subquery()
    )
    rows = session.execute(
        own.add_columns(first_question).order_by(
            Conversation.started_at.desc(), Conversation.id.desc()
        )
    )
    summaries = []
    for conversation, chosen, is_readable, question in rows:
        summary = ConversationSummary(
            id=conversation.id,
            property_id=chosen.id,
            property_name=chosen.name,
            started_at=conversation.started_at,
        )
        if is_readable:
            summary.first_question = question
        summaries.append(summary)
    return summaries


@router.get("/{conversation_id}", operation_id="getConversation", responses=NOT_FOUND)
def get_conversation(found: ReadableConversation) -> ConversationDetail:
    """自分の会話の、質問と答え。"""
    conversation, chosen = found
    return ConversationDetail.model_validate(
        {
            "id": conversation.id,
            "property_id": chosen.id,
            "property_name": chosen.name,
            "started_at": conversation.started_at,
            "messages": conversation.messages,
        },
        from_attributes=True,
    )
