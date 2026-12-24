from pydantic import BaseModel, ConfigDict


class CompanyDetail(BaseModel):
    """不動産会社。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
