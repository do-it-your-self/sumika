from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.memos.schemas import HasEditedPicture, MemoObject, NoteImagePlace, NoteLines, NoteText


class InquiryFileDetail(BaseModel):
    """文に添えたファイル。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    original_name: Annotated[str, Field(description="添えたときのファイル名")]
    content_type: str
    bytes: int


class QuotedMemo(BaseModel):
    """文に引用した、内見のメモ。書いた人が消すと、引用も無くなる。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    object: Annotated[MemoObject | None, Field(description="壁や床など、物でない所なら null")]
    text: NoteText
    note_strokes: NoteLines
    images: list[NoteImagePlace]
    has_edited_picture: HasEditedPicture
    created_at: datetime


class InquiryMessageDetail(BaseModel):
    """問い合わせの文か、担当者の返信。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    sender: Annotated[
        Literal["viewer", "company"], Field(description="viewer は内見している人、company は担当者")
    ]
    body: Annotated[str, Field(description="ファイルかメモだけを送ったときは空")]
    files: list[InquiryFileDetail]
    memos: Annotated[
        list[QuotedMemo], Field(description="引用したメモ。内見している人だけが引用する")
    ]
    created_at: datetime


class InquiryRoom(BaseModel):
    """1 つの物件に届いた問い合わせと返信。人ごとには分けない。"""

    property_id: int
    property_name: str
    messages: Annotated[list[InquiryMessageDetail], Field(description="古い順")]
    unanswered_count: Annotated[int, Field(description="まだ返信していない問い合わせの数")]
    can_reply: Annotated[
        bool, Field(description="返信を読める人がいる。無効にした内見用の URL の人は読めない")
    ]
