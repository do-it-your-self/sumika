from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, NonNegativeInt

from app.facts.schemas import AdoptedFacts
from app.photos.schemas import ViewerCamera
from app.scans.schemas import FileLocation

BoxPx = Annotated[
    tuple[int, int, int, int],
    Field(description="写真の中で物が写っている所。左、上、右、下の順（画素）"),
]

Position = tuple[FiniteFloat, FiniteFloat, FiniteFloat]
CoveringSplats = Annotated[
    list[tuple[NonNegativeInt, FiniteFloat]],
    Field(description="表面までの間に光線を遮った粒。家の Splat の中での番号と、遮った量"),
]


class LabelDetail(BaseModel):
    """物の名前。"""

    model_config = ConfigDict(from_attributes=True)

    label_id: Annotated[int, Field(description="粒ごとの名前のファイルにある番号")]
    name: Annotated[str, Field(description="英語名")]
    ja: Annotated[str, Field(description="日本語名")]
    kind: str


class OpeningSummary(BaseModel):
    """窓かドア。寸法などの値は entity_id に付く。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    entity_id: int
    kind: Literal["window", "door"]


class ObjectSummary(BaseModel):
    """物。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    entity_id: int
    local_id: Annotated[int, Field(description="粒ごとの物のファイルにある番号")]
    label: LabelDetail
    splat_count: Annotated[int, Field(description="粒の数")]
    box_min: Annotated[
        tuple[float, float, float], Field(description="物を囲む箱の、座標が小さい側の角")
    ]
    box_max: Annotated[
        tuple[float, float, float], Field(description="物を囲む箱の、座標が大きい側の角")
    ]
    thumbnail_photo_id: int | None
    opening: Annotated[OpeningSummary | None, Field(description="窓やドアのときだけ入る")]


class PointedPlace(BaseModel):
    """ペンで指した所。"""

    seen_from: Annotated[Position, Field(description="見ている位置")]
    surface: Annotated[Position, Field(description="光線の先に見えている、家の表面の点")]
    splats: CoveringSplats


class OpeningDetail(OpeningSummary):
    """窓かドアと、その値。"""

    facts: AdoptedFacts


class ObjectThumbnail(BaseModel):
    """物が一番よく写っている写真。"""

    photo_id: int
    box_px: BoxPx | None
    viewer_camera: ViewerCamera


class ObjectDetail(ObjectSummary):
    """物と、採用中の値、一番よく写っている写真。"""

    facts: AdoptedFacts
    opening: Annotated[OpeningDetail | None, Field(description="窓やドアのときだけ入る")]
    thumbnail: ObjectThumbnail | None


class ObjectPhotoDetail(BaseModel):
    """物が写っている写真 1 枚。"""

    photo_id: int
    rank: Annotated[int, Field(description="よく写っている順。1 が一番")]
    visible_splats: Annotated[int, Field(description="写真から見える粒の数")]
    agreeing_splats: Annotated[int, Field(description="見える粒のうち、切り抜きの中に入る数")]
    box_px: BoxPx
    in_frame: Annotated[bool, Field(description="物の全体が写真に収まっているか")]
    viewer_camera: ViewerCamera


class SplatNumbersLocation(FileLocation):
    """粒ごとの物の番号のファイル。家の Splat の粒の順に、1 粒に 2 バイト（リトルエンディアン）。"""

    object_number: Annotated[int, Field(description="ファイルの中での、この物の番号")]
