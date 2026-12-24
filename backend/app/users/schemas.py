from pydantic import BaseModel, ConfigDict


class UserDetail(BaseModel):
    """一般ユーザー。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
