from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.chat.schemas import Basis, CircledPlace


class AnswerParagraph(BaseModel):
    """答えの段落と、その根拠。"""

    text: str
    bases: list[Basis]


class QuestionMessage(BaseModel):
    """質問。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    role: Literal["user"]
    body: str
    circled: Annotated[
        list[CircledPlace] | None,
        Field(description="画面を囲んだ所。囲んでいなければ null"),
    ]
    created_at: Annotated[datetime, Field(description="質問した日時")]


class AnswerMessage(BaseModel):
    """質問への答え。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    role: Literal["assistant"]
    paragraphs: list[AnswerParagraph]
    created_at: Annotated[datetime, Field(description="答え終えた日時")]


class ChatMessagePage(BaseModel):
    """質問と答えの、ひと区切り。"""

    messages: Annotated[
        list[Annotated[QuestionMessage | AnswerMessage, Field(discriminator="role")]],
        Field(description="古い順"),
    ]
    has_earlier: Annotated[bool, Field(description="これより前のものがあるか")]
