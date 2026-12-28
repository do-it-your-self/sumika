from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.viewing_links.schemas import ViewingLinkDetail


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


class InquiryDetail(BaseModel):
    """会社に届いた問い合わせ。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    viewing_link: Annotated[
        ViewingLinkDetail | None,
        Field(description="問い合わせた人が開いた、内見用の URL。ログインした人なら null"),
    ]
    messages: Annotated[list[InquiryMessageDetail], Field(description="古い順")]
