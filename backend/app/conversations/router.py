from fastapi import APIRouter
from sqlalchemy import select

from app.conversations.models import Conversation, Message
from app.conversations.own_conversations import OwnConversations, ReadableConversation
from app.conversations.schemas import (
    AnswerMessage,
    ConversationDetail,
    ConversationSummary,
    QuestionMessage,
)
from app.database import DatabaseSession
from app.errors import NOT_FOUND, UNAUTHORIZED
from app.properties.models import PropertyScan
from app.viewing.default_scan import default_scan_of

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
    shown = default_scan_of(chosen)
    return ConversationDetail(
        id=conversation.id,
        property_id=chosen.id,
        property_name=chosen.name,
        started_at=conversation.started_at,
        messages=[_describe_message(message, shown) for message in conversation.messages],
    )


def _describe_message(message: Message, shown: PropertyScan) -> QuestionMessage | AnswerMessage:
    if message.role == "assistant":
        return AnswerMessage.model_validate(message)
    question = QuestionMessage.model_validate(message)
    if message.property_scan_id != shown.id:
        # 別のスキャンでは、同じ視点でも、違う所が見える
        question.viewpoint = None
    return question
