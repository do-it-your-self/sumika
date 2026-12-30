from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class NewInquiryMessage(BaseModel):
    """送る文。"""

    model_config = ConfigDict(extra="forbid")

    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class InquiryMessageDetail(BaseModel):
    """問い合わせの文か、担当者の返信。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    sender: Annotated[
        Literal["viewer", "company"], Field(description="viewer は内見している人、company は担当者")
    ]
    body: str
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
