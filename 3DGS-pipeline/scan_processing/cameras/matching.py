"""写真どうしで、同じ点を探す。"""

import tempfile
from collections.abc import Iterable, Sequence
from enum import StrEnum
from itertools import combinations
from pathlib import Path

import pycolmap
from PIL import Image

from scan_processing.cameras.colmap import run_colmap, write_list


class Device(StrEnum):
    """特徴点を探して見比べる計算に使うもの。"""

    GPU = "gpu"
    CPU = "cpu"


def guess_camera(photo: Path, focal_ratio: float) -> pycolmap.Camera:
    """位置の計算の出発点にするカメラ。本当の値は、レンズのゆがみも含めて、計算の中で求まる。"""
    with Image.open(photo) as image:
        width, height = image.size
    focal = focal_ratio * max(width, height)
    params = [focal, focal, width / 2, height / 2, 0, 0, 0, 0]
    return pycolmap.Camera(model="OPENCV", width=width, height=height, params=params)


def choose_pairs(names: Sequence[str], nearby: int, revisit_every: int) -> list[tuple[str, str]]:
    """比べる写真の組を選ぶ。names は、撮った順に並んだ写真の名前。

    撮った順が近い写真どうしと、歩いて戻ってきた場所を見つけるための、離れた写真どうしを組にする。
    """
    count = len(names)
    # nearby 枚先までの全部と、間隔を 2 倍ずつ広げた写真
    steps = {*range(1, nearby + 1), *(2**power for power in range(count.bit_length()))}
    pairs = {(first, first + step) for step in steps for first in range(count - step)}
    pairs.update(combinations(range(0, count, revisit_every), 2))
    return [(names[first], names[second]) for first, second in sorted(pairs)]


def match_photos(
    colmap: str,
    database: Path,
    folder: Path,
    names: Iterable[str],
    camera: pycolmap.Camera,
    pairs: Iterable[tuple[str, str]],
    device: Device,
) -> None:
    """写真の特徴点を探してから、組ごとに、2 枚に写っている同じ点を探す。

    途中で止まった database があれば、続きから探す。
    """
    features_found = database.with_name("features_found")
    if not features_found.exists():
        # 特徴点を続きから探すと、残りの写真は、別のカメラで撮ったものとして入ってしまう
        for path in database.parent.glob(f"{database.name}*"):
            path.unlink()
        find_features(colmap, database, folder, names, camera, device)
        features_found.touch()
    match_pairs(colmap, database, pairs, device)


def find_features(
    colmap: str,
    database: Path,
    folder: Path,
    names: Iterable[str],
    camera: pycolmap.Camera,
    device: Device,
) -> None:
    """写真の特徴点を database に足す。

    names は folder からの相対パスで、どれも camera で撮った写真とする。
    """
    with tempfile.TemporaryDirectory(dir=database.parent) as directory:
        run_colmap(
            colmap,
            "feature_extractor",
            {
                "database_path": database,
                "image_path": folder,
                "image_list_path": write_list(Path(directory) / "names.txt", names),
                "ImageReader.single_camera": 1,
                "ImageReader.camera_model": camera.model_name,
                "ImageReader.camera_params": camera.params_to_string(),
                "FeatureExtraction.use_gpu": int(device is Device.GPU),
            },
        )


def match_pairs(
    colmap: str, database: Path, pairs: Iterable[tuple[str, str]], device: Device
) -> None:
    """組ごとに、2 枚に写っている同じ点を探し、database に足す。"""
    with tempfile.TemporaryDirectory(dir=database.parent) as directory:
        lines = (f"{first} {second}" for first, second in pairs)
        run_colmap(
            colmap,
            "matches_importer",
            {
                "database_path": database,
                "match_list_path": write_list(Path(directory) / "pairs.txt", lines),
                "FeatureMatching.use_gpu": int(device is Device.GPU),
            },
        )


def count_matched_pairs(database: Path) -> int:
    """見比べた組のうち、同じ点が見つかった組を数える。"""
    with pycolmap.Database.open(database) as matches:
        # num_verified_image_pairs は、見つからなかった組も数える
        found, _ = matches.read_two_view_geometry_num_inliers()
    return len(found)
