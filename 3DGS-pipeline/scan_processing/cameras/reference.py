"""基準のスキャン。同じ家を撮った写真で、メートルの撮影位置が分かっているもの。

動画だけでは大きさと向きが決まらないので、この写真を目印にする。
images/ に写真を、sparse/0/ に COLMAP の形で撮影位置を置いたフォルダーで渡す。
"""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import pycolmap

from scan_processing.errors import ProcessingError
from scan_processing.images.blur import measure_photo_blur
from scan_processing.parallel import map_in_threads

PHOTOS = "images"


@dataclass(frozen=True)
class ReferenceScan:
    folder: Path
    camera: pycolmap.Camera
    poses: Mapping[str, pycolmap.Rigid3d]
    """写真の、folder からの相対パスごとの、撮影位置と向き。撮った順に並ぶ。"""


def load_reference(folder: Path) -> ReferenceScan:
    model_folder = folder / "sparse" / "0"
    if not model_folder.is_dir():
        raise ProcessingError(f"基準のスキャンの撮影位置が {model_folder} にありません")
    model = pycolmap.Reconstruction(model_folder)
    if model.num_cameras() != 1:
        raise ProcessingError(
            f"基準のスキャンの写真は、1 台のカメラで撮ったものにしてください"
            f"（{model_folder} に {model.num_cameras()} 台分あります）"
        )
    [camera] = model.cameras.values()
    images = [model.image(image_id) for image_id in model.reg_image_ids()]
    for image in images:
        # COLMAP に渡す写真の組は、空白で区切って書く
        if " " in image.name:
            raise ProcessingError(f"基準のスキャンの写真の名前に、空白は使えません（{image.name}）")
    poses = {f"{PHOTOS}/{image.name}": image.cam_from_world() for image in images}
    return ReferenceScan(folder, camera, dict(sorted(poses.items())))


def choose_landmarks(reference: ReferenceScan, every: int) -> list[str]:
    """目印にする写真を選ぶ。every 枚ごとに、一番くっきりした 1 枚にする。"""
    names = list(reference.poses)
    paths = [reference.folder / name for name in names]
    blurs = dict(zip(names, map_in_threads(measure_photo_blur, paths), strict=True))
    return [
        min(names[start : start + every], key=blurs.get) for start in range(0, len(names), every)
    ]
