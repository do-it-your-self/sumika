from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints


class NewCategory(BaseModel):
    """作るカテゴリー。"""

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class CategoryDetail(BaseModel):
    """会社が作ったカテゴリー。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
