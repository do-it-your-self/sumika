from itertools import pairwise
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field, FiniteFloat

from app.floors.floor_heights import SAME_FLOOR_RANGE

FloorHeight = Annotated[
    FiniteFloat, Field(description="床の高さ（メートル）。視点の y と同じ向きに測る")
]


class Floor(BaseModel):
    """物件の階と、そこに保存してあるもの。"""

    height_m: FloorHeight
    has_floor_plan: Annotated[bool, Field(description="間取り図を重ねてある")]
    room_count: Annotated[int, Field(description="描いてある部屋の数")]


class EditedFloor(BaseModel):
    """会社が直した階。"""

    height_m: FloorHeight
    previous_height_m: Annotated[
        FiniteFloat | None, Field(description="直す前の床の高さ。足した階では null")
    ]


def _check_floors_are_apart(floors: list[EditedFloor]) -> list[EditedFloor]:
    heights = sorted(floor.height_m for floor in floors)
    if any(upper - lower < SAME_FLOOR_RANGE for lower, upper in pairwise(heights)):
        raise ValueError("階と階の高さが近すぎます")
    previous = [floor.previous_height_m for floor in floors if floor.previous_height_m is not None]
    if len(set(previous)) < len(previous):
        raise ValueError("直す前の階が重なっています")
    return floors


EditedFloors = Annotated[
    list[EditedFloor], Field(min_length=1), AfterValidator(_check_floors_are_apart)
]
