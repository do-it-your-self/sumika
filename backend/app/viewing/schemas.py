from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.walk_area.schemas import WalkArea

IndoorFloorHeights = Annotated[
    list[float], Field(description="家の中の床の高さ。低い順。まだ測っていなければ空")
]


class Viewpoint(BaseModel):
    """家の中での視点。長さはメートル、角度はラジアン。"""

    model_config = ConfigDict(allow_inf_nan=False)

    x: float
    y: Annotated[float, Field(description="目の高さ。上へ行くほど大きい")]
    z: float
    yaw: Annotated[float, Field(description="左右の向き。0 で -z を向き、左へ回ると増える")]
    pitch: Annotated[float, Field(description="上下の向き。0 で水平、見上げると増える")]


class ViewingDetail(BaseModel):
    """内見を始めるために要るもの。"""

    property_name: str
    scan_key: Annotated[str, Field(description="見せる家のスキャン。物の一覧を読むときに使う")]
    start: Annotated[Viewpoint, Field(description="最初に立つ位置と向き")]
    walk_area: Annotated[
        WalkArea | None,
        Field(description="歩ける範囲。会社がまだ描いていなければ null で、どこでも歩ける"),
    ]
