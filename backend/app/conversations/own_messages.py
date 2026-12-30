"""自分の、1 つの物件についての質問と答え。

会話の行が分かれていても、読むときは 1 本の流れにする。
"""

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.chat.schemas import ChatTurn
from app.conversations.models import Conversation, Message
from app.viewing.record_owner import RecordOwner


def select_own_messages(owner: RecordOwner, property_id: int) -> Select[tuple[Message]]:
    """新しい順。"""
    return (
        select(Message)
        .join(Conversation, Message.conversation_id == Conversation.id)
        .where(owner.owns(Conversation), Conversation.property_id == property_id)
        .order_by(Message.id.desc())
    )


def read_history(
    session: Session, owner: RecordOwner, property_id: int, turns: int
) -> list[ChatTurn]:
    """直近の、質問と答えの組。古い順。"""
    newest = session.scalars(select_own_messages(owner, property_id).limit(turns * 2)).all()
    history: list[ChatTurn] = []
    question = None
    for message in reversed(newest):
        if message.role == "user":
            question = message.body
        elif question is not None:
            history.append(ChatTurn(question, message.body))
            question = None
    return history
