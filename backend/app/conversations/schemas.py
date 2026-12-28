from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.chat.schemas import Basis, CircledPlace
from app.viewing.schemas import Viewpoint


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
    viewpoint: Annotated[
        Viewpoint | None,
        Field(description="質問したときの視点。残っていないか、家のスキャンが替わったら null"),
    ]
    circled: Annotated[
        list[CircledPlace] | None,
        Field(
            description="画面を囲んだ所。線は、viewpoint から見た画面での位置。"
            "囲んでいなければ null"
        ),
    ]


class AnswerMessage(BaseModel):
    """質問への答え。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    role: Literal["assistant"]
    body: Annotated[str, Field(description="答えの全文。続けて質問するときに送る")]
    paragraphs: list[AnswerParagraph]


class ConversationSummary(BaseModel):
    """一覧に出す会話。"""

    id: int
    property_id: int
    property_name: str
    started_at: datetime
    first_question: Annotated[
        str | None, Field(description="物件の掲載が終わっていて、中身を読めないときは null")
    ] = None


class ConversationDetail(BaseModel):
    """会話の中身。"""

    id: int
    property_id: int
    property_name: str
    started_at: datetime
    messages: Annotated[
        list[Annotated[QuestionMessage | AnswerMessage, Field(discriminator="role")]],
        Field(description="古い順"),
    ]
