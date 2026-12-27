from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat

from app.floor_outline import FloorOutline
from app.floor_plans.schemas import FloorPlanInHouse, PlacedFloorPlan
from app.properties.schemas import RequiredText
from app.viewing.schemas import IndoorFloorHeights, Viewpoint


class RoomShape(BaseModel):
    """部屋の、会社が描く所。"""

    model_config = ConfigDict(from_attributes=True)

    name: Annotated[RequiredText, Field(description="部屋の名前。リビングなど")]
    floor_height_m: Annotated[
        FiniteFloat, Field(description="床の高さ（メートル）。視点の y と同じ向きに測る")
    ]
    outline: FloorOutline


class RoomDrawing(BaseModel):
    """部屋を描くときに要るもの。"""

    floor_heights_m: IndoorFloorHeights
    floor_plans: Annotated[list[PlacedFloorPlan], Field(description="重ねてある間取り図")]
    rooms: Annotated[list[RoomShape], Field(description="描いてある部屋")]


class RoomInHouse(RoomShape):
    """内見で見せる部屋。"""

    id: int
    viewpoint: Annotated[
        Viewpoint | None,
        Field(description="部屋へ移ったときの視点。部屋の中で撮った写真が無ければ null"),
    ]


class HouseMap(BaseModel):
    """内見で見せる、上から見た家の地図の中身。"""

    floor_heights_m: IndoorFloorHeights
    floor_plans: Annotated[
        list[FloorPlanInHouse], Field(description="会社が重ねた間取り図。無い階もある")
    ]
    rooms: Annotated[list[RoomInHouse], Field(description="会社が描いた部屋")]
