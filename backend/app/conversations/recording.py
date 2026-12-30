"""チャットの質問と答えを、会話に残す。"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Annotated

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.chat.schemas import AnswerBasis, AnswerText, ChatQuestion, CircledPlace
from app.conversations.models import Conversation, Message
from app.conversations.schemas import AnswerParagraph
from app.database import SessionOpener
from app.viewing.default_scan import default_scan_of
from app.viewing.record_owner import CurrentRecordOwner, RecordOwner
from app.viewing.viewable_properties import ViewableProperty
from app.viewing_links.models import ViewingLink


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
    owner: RecordOwner
    property_id: int
    property_scan_id: int

    def record(
        self,
        question: ChatQuestion,
        circled: list[CircledPlace],
        asked_at: datetime,
        answer: str,
        record: AnswerRecord,
    ) -> None:
        """質問と答えを残す。最初の質問なら、会話を新しく作る。"""
        with self.open_session() as session:
            conversation_id = self._find_conversation(session)
            if conversation_id is None:
                conversation = Conversation(
                    user_id=self.owner.user_id,
                    viewing_link_id=self.owner.viewing_link_id,
                    property_id=self.property_id,
                    started_at=asked_at,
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

    def _find_conversation(self, session: Session) -> int | None:
        """その物件の、いちばん新しい会話。"""
        if self.owner.viewing_link_id is not None:
            # 同じ URL の人が同時に最初の質問をしても、会話が 2 つにならないように、順に残す
            session.get_one(ViewingLink, self.owner.viewing_link_id, with_for_update=True)
        return session.scalar(
            select(Conversation.id)
            .where(self.owner.owns(Conversation), Conversation.property_id == self.property_id)
            .order_by(Conversation.id.desc())
            .limit(1)
        )


def prepare_recorder(
    chosen: ViewableProperty, owner: CurrentRecordOwner, open_session: SessionOpener
) -> ConversationRecorder:
    return ConversationRecorder(open_session, owner, chosen.id, default_scan_of(chosen).id)


Recorder = Annotated[ConversationRecorder, Depends(prepare_recorder)]
