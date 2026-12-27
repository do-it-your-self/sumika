"""チャットの API が受け取る質問と、少しずつ返す答えの形。"""

from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    Base64Bytes,
    BaseModel,
    ConfigDict,
    Field,
    FiniteFloat,
    StringConstraints,
)

from app.facts.schemas import FactSource
from app.viewing.schemas import Viewpoint


def _refuse_lone_surrogate(text: str) -> str:
    """対になっていないサロゲート文字は、AI の API に送れない。答えを返し始める前に断る。"""
    try:
        text.encode()
    except UnicodeEncodeError:
        raise ValueError("送れない文字が入っています") from None
    return text


def _refuse_nul(text: str) -> str:
    """DB に残せない NUL 文字を、答えを返し始める前に断る。"""
    if "\0" in text:
        raise ValueError("使えない文字が入っています")
    return text


QuestionText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=1000),
    AfterValidator(_refuse_lone_surrogate),
    AfterValidator(_refuse_nul),
]


class ChatTurn(BaseModel):
    """前の質問と、その答え。"""

    model_config = ConfigDict(extra="forbid")

    question: QuestionText
    answer: Annotated[
        str,
        StringConstraints(min_length=1, max_length=16000),
        AfterValidator(_refuse_lone_surrogate),
        Field(description="answer_end で受け取った answer"),
    ]


CircleLine = Annotated[
    list[tuple[FiniteFloat, FiniteFloat]],
    Field(
        min_length=1,
        description="囲んだ線。点は x と y で、画面の中央が 0、画面の高さが 1。y は下が正",
    ),
]


class Circle(BaseModel):
    """画面をペンで囲んだ所。"""

    model_config = ConfigDict(extra="forbid")

    line: CircleLine
    object_id: Annotated[
        int | None, Field(description="囲んだ物。壁の一部など、物でない所なら null")
    ]


class CircledScreen(BaseModel):
    """ペンで囲んだ画面。"""

    model_config = ConfigDict(extra="forbid")

    circles: Annotated[list[Circle], Field(min_length=1)]
    picture: Annotated[
        Base64Bytes,
        Field(description="囲んだ線を描いた、画面の JPEG の画像。答えるときに見て、残さない"),
    ]


class ChatQuestion(BaseModel):
    """家についての質問。続けて質問するときは、それまでのやり取りも送る。"""

    model_config = ConfigDict(extra="forbid")

    question: QuestionText
    history: Annotated[
        list[ChatTurn], Field(description="古い順。AI には、新しいものから決まった数だけを送る")
    ] = []
    viewpoint: Annotated[
        Viewpoint | None,
        Field(
            description="質問したときの視点。画面を囲んだ質問では、囲んだときの視点。"
            "会話に残し、答えには使わない"
        ),
    ] = None
    screen: Annotated[
        CircledScreen | None, Field(description="画面を囲んで質問するときだけ送る")
    ] = None


class DocumentPage(BaseModel):
    """資料に添えた、画像か PDF のページ。"""

    model_config = ConfigDict(frozen=True)

    page_id: int
    file_name: str
    page_number: Annotated[int | None, Field(description="PDF のページ。画像なら null")]


class DocumentBasis(BaseModel):
    """物件の資料。"""

    model_config = ConfigDict(frozen=True)

    type: Literal["document"] = "document"
    document_id: int
    title: str
    page: Annotated[
        DocumentPage | None,
        Field(
            description="根拠にしたページ。物件を持つ会社の人にだけ届く。"
            "資料の本文が根拠のときと、ほかの人には null"
        ),
    ] = None


class HouseObject(BaseModel):
    """家の中にある物。"""

    model_config = ConfigDict(frozen=True)

    object_id: int
    name: Annotated[str, Field(description="画面での呼び名。窓 3 や机 など")]


class CircledPlace(BaseModel):
    """質問のときに囲んだ所と、そこにある物。"""

    line: CircleLine
    object: Annotated[HouseObject | None, Field(description="壁の一部など、物でない所なら null")]


class FactBasis(BaseModel):
    """採用中の値。"""

    model_config = ConfigDict(frozen=True)

    type: Literal["fact"] = "fact"
    fact_id: int
    name: Annotated[str, Field(description="何の値か。窓の幅 など")]
    source: FactSource
    objects: Annotated[
        tuple[HouseObject, ...],
        Field(description="どの物の値か。物どうしの距離などでは、相手の物も入る"),
    ]


class RoomBasis(BaseModel):
    """会社が描いた部屋。"""

    model_config = ConfigDict(frozen=True)

    type: Literal["room"] = "room"
    objects: Annotated[
        tuple[HouseObject, ...],
        Field(description="どの部屋にあるかを示した物。部屋の名前だけなら空"),
    ]


class GeneralKnowledgeBasis(BaseModel):
    """この物件に限らない、一般の知識。"""

    model_config = ConfigDict(frozen=True)

    type: Literal["general_knowledge"] = "general_knowledge"


class ScreenBasis(BaseModel):
    """質問に付いた、画面の絵。"""

    model_config = ConfigDict(frozen=True)

    type: Literal["screen"] = "screen"


# type 文で書くと、画面用の型にも、この名前で載る
type Basis = Annotated[
    DocumentBasis | FactBasis | RoomBasis | ScreenBasis | GeneralKnowledgeBasis,
    Field(discriminator="type"),
]


class AnswerText(BaseModel):
    """段落の文の続き。"""

    type: Literal["answer_text"] = "answer_text"
    paragraph: Annotated[int, Field(description="段落の番号。0 から始まる")]
    text: str


class AnswerBasis(BaseModel):
    """段落の根拠。1 つの段落に、いくつか届くことも、1 つも届かないこともある。"""

    type: Literal["answer_basis"] = "answer_basis"
    paragraph: int
    basis: Basis


class ConversationSaved(BaseModel):
    """質問と答えを、会話に残した。answer_end の直前に届く。"""

    type: Literal["conversation_saved"] = "conversation_saved"
    conversation_id: Annotated[int, Field(description="続けて質問するときに送る")]


class AnswerEnd(BaseModel):
    """答えの終わり。"""

    type: Literal["answer_end"] = "answer_end"
    answer: Annotated[str, Field(description="続けて質問するときに、history に入れて送る答え")]


class AnswerFailure(BaseModel):
    """答えられなかった、または途中で止まった。このあとには何も届かない。"""

    type: Literal["answer_failure"] = "answer_failure"
    reason: Annotated[
        Literal["busy", "unavailable", "refused", "too_long"],
        Field(
            description="busy は混雑で、少し待つと答えられることがある。"
            "unavailable は、設定を直すまで答えられない。"
            "refused は、AI が答えるのを断った。"
            "too_long は、答えが長すぎて途中で切れた"
        ),
    ]


type AnswerEvent = Annotated[
    AnswerText | AnswerBasis | ConversationSaved | AnswerEnd | AnswerFailure,
    Field(discriminator="type"),
]
