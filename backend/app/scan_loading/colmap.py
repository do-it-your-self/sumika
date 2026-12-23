"""COLMAP が求めた撮影位置のファイル（cameras.bin と images.bin）を読む。"""

import struct
from dataclasses import dataclass
from pathlib import Path

COUNT = struct.Struct("<Q")
CAMERA = struct.Struct("<IiQQ")  # 番号、モデル、幅、高さ
PINHOLE_PARAMS = struct.Struct("<4d")
IMAGE = struct.Struct("<I4d3dI")  # 番号、向き、移動、カメラの番号
POINT = struct.Struct("<2dq")  # 写真の中の点の位置と、3D の点の番号

PINHOLE = 1


@dataclass(frozen=True)
class ColmapCamera:
    id: int
    width: int
    height: int
    params: tuple[float, float, float, float]  # fx、fy、cx、cy


@dataclass(frozen=True)
class ColmapImage:
    """写真 1 枚の姿勢。COLMAP の座標を、カメラの座標に移す。"""

    name: str
    camera_id: int
    rotation: tuple[float, float, float, float]  # 四元数。w、x、y、z の順
    translation: tuple[float, float, float]


def read_cameras(path: Path) -> list[ColmapCamera]:
    """成果物の写真はゆがみを取ってあるので、カメラのモデルはどれも PINHOLE になる。"""
    data = path.read_bytes()
    (count,) = COUNT.unpack_from(data)
    offset = COUNT.size
    cameras = []
    for _ in range(count):
        camera_id, model, width, height = CAMERA.unpack_from(data, offset)
        if model != PINHOLE:
            raise ValueError(f"{path} のカメラ {camera_id} は PINHOLE ではありません")
        params = PINHOLE_PARAMS.unpack_from(data, offset + CAMERA.size)
        cameras.append(ColmapCamera(camera_id, width, height, params))
        offset += CAMERA.size + PINHOLE_PARAMS.size
    return cameras


def read_images(path: Path) -> list[ColmapImage]:
    data = path.read_bytes()
    (count,) = COUNT.unpack_from(data)
    offset = COUNT.size
    images = []
    for _ in range(count):
        _, qw, qx, qy, qz, tx, ty, tz, camera_id = IMAGE.unpack_from(data, offset)
        name_start = offset + IMAGE.size
        name_end = data.index(b"\0", name_start)
        name = data[name_start:name_end].decode()
        images.append(ColmapImage(name, camera_id, (qw, qx, qy, qz), (tx, ty, tz)))
        (point_count,) = COUNT.unpack_from(data, name_end + 1)
        offset = name_end + 1 + COUNT.size + point_count * POINT.size
    return images
