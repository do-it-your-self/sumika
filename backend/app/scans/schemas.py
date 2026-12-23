from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.facts.schemas import AdoptedFacts


class ScanSummary(BaseModel):
    """スキャン。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    entity_id: int
    key: str
    room_key: str | None
    name: str
    frame: Annotated[str, Field(description="座標の決め方")]
    units: Annotated[str, Field(description="座標の単位")]
    created_at: datetime


class ScanDetail(ScanSummary):
    """スキャンと、その座標の値。"""

    colmap_to_viewer: Annotated[
        list[list[float]],
        Field(description="COLMAP の座標をビューアーの座標に移す 4×4 の行列"),
    ]
    facts: AdoptedFacts
