from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class ViewerCamera(BaseModel):
    """ビューアー（three.js）にそのまま置けるカメラ。写真を撮った位置・向き・画角になる。"""

    position: Annotated[tuple[float, float, float], Field(description="ビューアーの座標での位置")]
    quaternion: Annotated[
        tuple[float, float, float, float], Field(description="向き。x、y、z、w の順")
    ]
    fov_y_deg: Annotated[float, Field(description="縦の画角（度）")]
    aspect: Annotated[float, Field(description="写真の、幅 ÷ 高さ")]


class CameraDetail(BaseModel):
    """撮ったカメラ。長さの単位は画素。"""

    model_config = ConfigDict(from_attributes=True)

    model: Annotated[str, Field(description="COLMAP のカメラのモデル")]
    width: int
    height: int
    fx: float
    fy: float
    cx: float
    cy: float
    params: Annotated[list[float], Field(description="COLMAP のカメラの係数")]


class ColmapPose(BaseModel):
    """COLMAP が求めた姿勢。COLMAP の座標を、カメラの座標に移す。"""

    model_config = ConfigDict(from_attributes=True)

    qw: float
    qx: float
    qy: float
    qz: float
    tx: float
    ty: float
    tz: float


class PhotoDetail(BaseModel):
    """写真 1 枚と、撮った姿勢とカメラ。"""

    id: int
    scan_id: int
    entity_id: int
    name: str
    kind: Annotated[
        Literal["real", "restored"], Field(description="real：撮った写真。restored：直した画面")
    ]
    used_for_training: bool
    frame_index: Annotated[int | None, Field(description="動画のフレーム番号")]
    time_s: Annotated[float | None, Field(description="動画の時刻（秒）")]
    blur: Annotated[float | None, Field(description="ぼやけ。小さいほどくっきり")]
    colmap_pose: ColmapPose
    camera: CameraDetail
    viewer_camera: ViewerCamera
