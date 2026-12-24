"""基準のスキャン。同じ家を撮った写真で、メートルの撮影位置が分かっているもの。

動画だけでは大きさと向きが決まらないので、この写真を目印にする。
images/ に写真を、sparse/0/ に COLMAP の形で撮影位置を置いたフォルダーで渡す。
座標は、1 が 1 m で、y 軸が下を向くものとする。家の座標はこれに合わせるので、上下の向きが違うと、
目の高さや床の高さを使う工程が、どれも間違う。
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pycolmap
from PIL import Image

from scan_processing.errors import ProcessingError
from scan_processing.images.blur import measure_photo_blur
from scan_processing.parallel import map_in_threads

PHOTOS = "images"
MODEL = "sparse/0"
# 見上げたり見下ろしたりした写真があっても、下向きの平均は y 軸の近くになる
MAX_TILT_DEG = 45
# 見上げたり見下ろしたりしても、横の軸の平均は縮まないので、わずかな差では横倒しと決めない
SIDEWAYS_TIMES = 2


@dataclass(frozen=True)
class ReferenceScan:
    folder: Path
    camera: pycolmap.Camera
    poses: Mapping[str, pycolmap.Rigid3d]
    """写真の、folder からの相対パスごとの、撮影位置と向き。撮った順に並ぶ。"""


def load_reference(folder: Path) -> ReferenceScan:
    model_folder = folder / MODEL
    model = _read_model(model_folder)
    if model.num_cameras() != 1:
        raise ProcessingError(
            f"基準のスキャンの写真は、1 台のカメラで撮ったものにしてください"
            f"（{model_folder} に {model.num_cameras()} 台分あります）"
        )
    [camera] = model.cameras.values()
    images = [model.image(image_id) for image_id in model.reg_image_ids()]
    for image in images:
        # COLMAP は、空白で区切った名前の一覧を読み、半角でない文字の入ったファイルを開けない
        if " " in image.name or not image.name.isascii():
            raise ProcessingError(
                "基準のスキャンの写真の名前には、空白のほかの、半角の英数字と記号だけを使ってください"
                f"（{image.name}）"
            )
    _require_y_down(images)
    poses = {f"{PHOTOS}/{image.name}": image.cam_from_world() for image in images}
    return ReferenceScan(folder, camera, dict(sorted(poses.items())))


def _read_model(folder: Path) -> pycolmap.Reconstruction:
    if not folder.is_dir():
        raise ProcessingError(f"基準のスキャンの撮影位置が {folder} にありません")
    try:
        model = pycolmap.Reconstruction(folder)
    except Exception as error:  # 壊れ方によって、違う種類の例外が出る
        raise ProcessingError(
            f"基準のスキャンの撮影位置を {folder} から読めません。cameras、images、points3D の"
            "ファイルがそろっていて、途中で切れていないかを確かめてください"
        ) from error
    if model.num_reg_images() == 0:
        raise ProcessingError(f"{folder} に、写真の撮影位置が 1 枚分もありません")
    return model


def _require_y_down(images: Sequence[pycolmap.Image]) -> None:
    rotations = [image.cam_from_world().rotation.matrix() for image in images]
    side, down, _ = np.mean(rotations, axis=0)
    # 歩きながら向きを変えると、縦の軸のほかは打ち消し合う。横倒しで保存した写真では、横の軸が残る
    if np.linalg.norm(side) > SIDEWAYS_TIMES * np.linalg.norm(down):
        down = side
        if side[1] < 0:
            # 右と左のどちらに倒したかで、向きが逆になる
            down = -side
    if down[1] < np.linalg.norm(down) * np.cos(np.radians(MAX_TILT_DEG)):
        raise ProcessingError(
            "基準のスキャンの撮影位置を、y 軸が下を向く座標にしてください。写真の下向きの平均が、"
            f"y 軸から {MAX_TILT_DEG} 度より離れています（写真が上下逆さまでも、こうなります）"
        )


def check_photos(reference: ReferenceScan) -> None:
    """どの写真も最後まで読めて、撮影位置のカメラで撮った大きさであることを確かめる。"""
    camera = reference.camera

    def check(name: str) -> None:
        path = reference.folder / name
        if not path.is_file():
            raise ProcessingError(f"基準のスキャンの写真 {path} がありません")
        try:
            with Image.open(path) as photo:
                photo.load()
        except (OSError, SyntaxError) as error:
            raise ProcessingError(
                f"基準のスキャンの写真 {path} を読めません。途中で切れていないかを確かめてください"
            ) from error
        if photo.size != (camera.width, camera.height):
            raise ProcessingError(
                f"基準のスキャンの写真 {path} の大きさは {photo.width}×{photo.height} ですが、"
                f"撮影位置は {camera.width}×{camera.height} の写真のものです。"
                "撮影位置の計算に使った写真を置いてください"
            )

    for _ in map_in_threads(check, reference.poses):
        pass


def choose_landmarks(reference: ReferenceScan, names: Sequence[str], every: int) -> list[str]:
    """目印にする写真を names から選ぶ。every 枚ごとに、一番くっきりした 1 枚にする。"""
    paths = [reference.folder / name for name in names]
    blurs = dict(zip(names, map_in_threads(measure_photo_blur, paths), strict=True))
    return [
        min(names[start : start + every], key=blurs.get) for start in range(0, len(names), every)
    ]
