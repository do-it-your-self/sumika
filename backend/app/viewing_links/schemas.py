from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class ViewingLinkDetail(BaseModel):
    """発行した内見用の URL。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    token: Annotated[str, Field(description="画面のアドレス /viewings/{token} に入れる文字列")]
    password: Annotated[str, Field(description="数字 4 桁")]
    created_at: datetime
    disabled_at: Annotated[datetime | None, Field(description="使える間は null")]


class OpenedViewingLink(BaseModel):
    """パスワードを確かめた、内見用の URL。"""

    model_config = ConfigDict(from_attributes=True)

    property_id: int
