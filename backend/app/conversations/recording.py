"""チャットの質問と答えを、会話に残す。"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Annotated

from fastapi import Depends, HTTPException, Query

from app.chat.schemas import AnswerBasis, AnswerText, ChatQuestion, CircledPlace
from app.conversations.models import Conversation, Message
from app.conversations.own_conversations import OwnConversations
from app.conversations.schemas import AnswerParagraph
from app.database import DatabaseSession, SessionOpener
from app.users.logged_in_person import LoggedInPerson
from app.viewing.default_scan import default_scan_of
from app.viewing.viewable_properties import ViewableProperty


@dataclass
class AnswerRecord:
    """少しずつ届く答えを、段落ごとにまとめる。"""

    paragraphs: list[AnswerParagraph] = field(default_factory=list)

    def add(self, piece: AnswerText | AnswerBasis) -> None:
        # 段落は、番号の順に、抜けずに届く
        if piece.paragraph == len(self.paragraphs):
            self.paragraphs.append(AnswerParagraph(text="", bases=[]))
        paragraph = self.paragraphs[piece.paragraph]
        if isinstance(piece, AnswerText):
            paragraph.text += piece.text
        else:
            paragraph.bases.append(piece.basis)


@dataclass(frozen=True)
class ConversationRecorder:
    """答えを返し終えるころには、リクエストの Session は閉じているので、残すときに開く。"""

    open_session: SessionOpener
    user_id: int
    property_id: int
    property_scan_id: int
    # 続きの質問なら、続ける会話
    conversation_id: int | None

    def record(
        self,
        question: ChatQuestion,
        circled: list[CircledPlace],
        asked_at: datetime,
        answer: str,
        record: AnswerRecord,
    ) -> int:
        """質問と答えを残し、会話の ID を返す。最初の質問なら、会話を新しく作る。"""
        with self.open_session() as session:
            conversation_id = self.conversation_id
            if conversation_id is None:
                conversation = Conversation(
                    user_id=self.user_id, property_id=self.property_id, started_at=asked_at
                )
                session.add(conversation)
                session.flush()
                conversation_id = conversation.id
            asked = Message(
                conversation_id=conversation_id,
                role="user",
                body=question.question,
                property_scan_id=self.property_scan_id,
                created_at=asked_at,
            )
            if question.viewpoint is not None:
                asked.viewpoint = question.viewpoint.model_dump()
            if circled:
                asked.circled = [place.model_dump() for place in circled]
            session.add(asked)
            # 質問と答えは、ID の順に並べる
            session.flush()
            session.add(
                Message(
                    conversation_id=conversation_id,
                    role="assistant",
                    body=answer,
                    paragraphs=[paragraph.model_dump() for paragraph in record.paragraphs],
                    created_at=datetime.now(asked_at.tzinfo),
                )
            )
            session.commit()
            return conversation_id


def prepare_recorder(
    chosen: ViewableProperty,
    person: LoggedInPerson,
    own: OwnConversations,
    session: DatabaseSession,
    open_session: SessionOpener,
    conversation_id: Annotated[
        int | None,
        Query(description="続ける会話。conversation_saved で受け取る。無ければ、新しく始める"),
    ] = None,
) -> ConversationRecorder:
    """続ける会話が、その人の、その物件の会話であることを、AI に質問する前に確かめる。"""
    if conversation_id is not None:
        continued = own.where(
            Conversation.id == conversation_id, Conversation.property_id == chosen.id
        )
        if session.execute(continued).one_or_none() is None:
            raise HTTPException(404, "続ける会話が見つかりません")
    return ConversationRecorder(
        open_session, person.id, chosen.id, default_scan_of(chosen).id, conversation_id
    )


Recorder = Annotated[ConversationRecorder, Depends(prepare_recorder)]
