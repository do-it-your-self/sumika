from typing import Annotated

from pydantic import BaseModel, Field


class Viewpoint(BaseModel):
    """家の中での視点。長さはメートル、角度はラジアン。"""

    x: float
    y: Annotated[float, Field(description="目の高さ。上へ行くほど大きい")]
    z: float
    yaw: Annotated[float, Field(description="左右の向き。0 で -z を向き、左へ回ると増える")]
    pitch: Annotated[float, Field(description="上下の向き。0 で水平、見上げると増える")]


class ViewingDetail(BaseModel):
    """内見を始めるために要るもの。"""

    property_name: str
    scan_key: Annotated[str, Field(description="見せる家のスキャンの key。家についての質問に使う")]
    start: Annotated[Viewpoint, Field(description="最初に立つ位置と向き")]
