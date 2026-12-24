from typing import Annotated, Self

from pydantic import BaseModel, Field, FiniteFloat, model_validator
from pydantic_core import PydanticCustomError

from app.rooms.floor_outline import FloorOutline, FloorPoint, is_inside

FloorHeight = Annotated[
    FiniteFloat, Field(description="床の高さ（メートル）。視点の y と同じ向きに測る")
]


class WalkFloor(BaseModel):
    """同じ高さの床の上の、歩ける所。"""

    floor_height_m: FloorHeight
    outline: FloorOutline


class WalkStairs(BaseModel):
    """歩いて上り下りできる階段。線に沿って、床の高さが下の階から上の階まで変わる。"""

    lower_floor_height_m: FloorHeight
    upper_floor_height_m: FloorHeight
    path: Annotated[
        list[FloorPoint],
        Field(min_length=2, description="階段の真ん中を、下の端から上の端までなぞった線の点"),
    ]
    width_m: Annotated[FiniteFloat, Field(gt=0, description="階段の幅（メートル）")]


class StandingPlace(BaseModel):
    """立つ位置と向き。"""

    floor_height_m: FloorHeight
    x: FiniteFloat
    z: FiniteFloat
    yaw: Annotated[FiniteFloat, Field(description="左右の向き。0 で -z を向き、左へ回ると増える")]


class WalkArea(BaseModel):
    """内見で歩ける範囲と、最初に立つ位置。"""

    floors: Annotated[list[WalkFloor], Field(min_length=1)]
    stairs: list[WalkStairs]
    start: Annotated[StandingPlace, Field(description="最初に立つ位置と向き")]

    @model_validator(mode="after")
    def check_stairs_and_start(self) -> Self:
        if any(row.lower_floor_height_m >= row.upper_floor_height_m for row in self.stairs):
            raise PydanticCustomError("stairs_order", "階段は、下の階から上の階へ描いてください")
        if not any(
            floor.floor_height_m == self.start.floor_height_m
            and is_inside(floor.outline, self.start.x, self.start.z)
            for floor in self.floors
        ):
            raise PydanticCustomError(
                "start_outside", "最初に立つ位置を、歩ける範囲の中に置いてください"
            )
        return self


class WalkAreaDrawing(BaseModel):
    """歩ける範囲を描く画面に要るもの。"""

    property_name: str
    floor_heights_m: Annotated[list[float], Field(description="家の中の床の高さ。低い順")]
    walk_area: Annotated[WalkArea | None, Field(description="まだ描いていなければ null")]
