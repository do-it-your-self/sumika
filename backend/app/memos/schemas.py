from datetime import datetime
from typing import Annotated

from pydantic import Base64Bytes, BaseModel, ConfigDict, Field, FiniteFloat

from app.objects.schemas import CoveringSplats, LabelDetail, Position
from app.viewing.schemas import Viewpoint

Point = tuple[FiniteFloat, FiniteFloat]


class MemoContent(BaseModel):
    """メモの、書いた人が残す所。"""

    model_config = ConfigDict(from_attributes=True)

    strokes: Annotated[
        list[Annotated[list[Point], Field(min_length=1)]],
        Field(
            min_length=1,
            description="手書きの線。点は x と y で、画面の中央が 0、画面の高さが 1。y は下が正",
        ),
    ]
    viewpoint: Annotated[Viewpoint, Field(description="書いたときの視点")]


class NewMemo(MemoContent):
    anchor: Annotated[Position, Field(description="書いた線の先に見えている、家の表面の点")]
    splats: CoveringSplats
    object_id: Annotated[
        int | None, Field(description="囲んだ物。囲まずに書いたときや、物でない所なら null")
    ] = None
    thumbnail: Annotated[Base64Bytes, Field(description="書いたときの画面を縮めた JPEG の画像")]


class MemoObject(BaseModel):
    """メモを書いた物。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    label: LabelDetail


class MemoDetail(MemoContent):
    """手書きのメモ。"""

    id: int
    anchor: Annotated[Position, Field(description="札を立てる点")]
    object: Annotated[MemoObject | None, Field(description="壁や床など、物でない所なら null")]
    created_at: datetime


class MemoScene(BaseModel):
    """メモを書いた場面。"""

    object: Annotated[MemoObject | None, Field(description="壁や床など、物でない所なら null")]
    viewpoint: Annotated[
        Viewpoint | None,
        Field(description="書いたときの視点。書いた後に、内見で見せる家が替わっていれば null"),
    ]


class MemoSummary(BaseModel):
    """一覧に出すメモ。"""

    id: int
    property_id: int
    property_name: str
    created_at: datetime
    scene: Annotated[
        MemoScene | None, Field(description="物件の掲載が終わっていて、見られないときは null")
    ] = None
