from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, model_validator

from app.floor_outline import FloorPoint
from app.viewing.schemas import IndoorFloorHeights


class FloorPlanPin(BaseModel):
    """間取り図の画像と、家の床で、同じ所を指す点。"""

    on_image: Annotated[
        tuple[FiniteFloat, FiniteFloat],
        Field(description="画像の左上からの、右と下への長さ。画像の幅を 1 とする"),
    ]
    on_floor: Annotated[FloorPoint, Field(description="床の上の x と z（メートル）")]


class FloorPlanPlacement(BaseModel):
    """1 つの階に重ねる間取り図の、位置と大きさと向き。"""

    model_config = ConfigDict(from_attributes=True)

    floor_height_m: Annotated[
        FiniteFloat, Field(description="床の高さ（メートル）。視点の y と同じ向きに測る")
    ]
    pins: Annotated[
        tuple[FloorPlanPin, FloorPlanPin],
        Field(description="離れた 2 か所。この 2 つで、位置と大きさと向きが決まる"),
    ]

    @model_validator(mode="after")
    def _check_pins_are_apart(self) -> Self:
        first, second = self.pins
        if first.on_image == second.on_image or first.on_floor == second.on_floor:
            raise ValueError("2 つの点は、離れた所にしてください")
        return self


class PlacedFloorPlan(FloorPlanPlacement):
    """会社が重ねた間取り図。"""

    file_id: Annotated[int, Field(description="資料に添えた画像か PDF")]
    page_number: Annotated[int, Field(ge=1, description="PDF の何ページ目か。画像は 1")]


class FloorPlanInHouse(FloorPlanPlacement):
    """内見で見せる間取り図。"""

    id: int


class PlanCandidate(BaseModel):
    """資料に添えてある、間取り図に選べる画像と PDF。"""

    file_id: int
    original_name: str
    content_type: str


class PlanPages(BaseModel):
    """間取り図に選ぶファイルの、ページの数。画像は 1。"""

    page_count: int


class FloorPlanDrawing(BaseModel):
    """間取り図を重ねるときに要るもの。"""

    building_floors: Annotated[
        int | None, Field(description="物件情報の、建物の階数。入れていなければ null")
    ]
    floor_heights_m: IndoorFloorHeights
    candidates: list[PlanCandidate]
    floor_plans: Annotated[list[PlacedFloorPlan], Field(description="重ねてある間取り図")]
