from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.properties.schemas import RequiredText


class DocumentText(BaseModel):
    """資料の、会社が書く所。"""

    title: RequiredText
    body_md: Annotated[str | None, Field(description="本文（Markdown）。まだ書いていなければ null")]


class DocumentDetail(BaseModel):
    """物件の資料。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    body_md: str | None
