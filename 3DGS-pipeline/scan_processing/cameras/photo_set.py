"""レンズのゆがみを取った写真と、その撮影位置の一式。

images/ に写真を、sparse/0/ に COLMAP の形で撮影位置を置く。
"""

import os
import tempfile
from collections.abc import Collection, Iterable
from itertools import batched
from pathlib import Path

import pycolmap

from scan_processing.cameras.colmap import leave_out, run_colmap
from scan_processing.video.selection import ScoredFrame

IMAGES = "images"
MODEL = "sparse/0"
HELD_OUT_EVERY = 20


def undistort_photos(
    colmap: str, model: Path, photos: Path, names: Collection[str], output: Path, quality: int
) -> set[str]:
    """names のうち位置の決まっている写真のゆがみを取り、output に一式を書く。写真の名前を返す。"""
    output.mkdir()
    with tempfile.TemporaryDirectory(dir=output) as directory:
        chosen = Path(directory) / "chosen"
        chosen.mkdir()
        _write_only(model, names, chosen)
        straight = Path(directory) / "straight"
        run_colmap(
            colmap,
            "image_undistorter",
            {
                "image_path": photos,
                "input_path": chosen,
                "output_path": straight,
                "jpeg_quality": quality,
            },
        )
        light = _drop_observations(pycolmap.Reconstruction(straight / "sparse"))
        (output / MODEL).mkdir(parents=True)
        light.write(output / MODEL)
        (straight / "images").rename(output / IMAGES)
    return {image.name for image in light.images.values()}


def choose_held_out(frames: Iterable[ScoredFrame], placed: Collection[str]) -> list[ScoredFrame]:
    """学習に使わずに、学習の結果の採点に使う写真を選ぶ。

    動画から選んだ全部の写真（frames）を、撮った順に HELD_OUT_EVERY 枚ずつ区切り、区切りごとに、
    位置の求まった写真（placed）のうち一番くっきりした 1 枚にする。位置の求まる写真は、流し直すと
    何枚か変わることがある。placed だけを数えて選ぶと、1 枚の違いで、その後ろが全部入れ替わり、
    前の学習の結果と比べられなくなる。
    """
    groups = (
        [frame for frame in group if frame.photo_name in placed]
        for group in batched(frames, HELD_OUT_EVERY)
    )
    return [min(group, key=lambda frame: frame.blur) for group in groups if group]


def pick_photos(source: Path, names: Collection[str], output: Path) -> None:
    """一式から、names の写真だけの一式を作る。写真は写さずに、同じファイルを指す。"""
    (output / MODEL).mkdir(parents=True)
    _write_only(source / MODEL, names, output / MODEL)
    (output / IMAGES).mkdir()
    for name in names:
        os.link(source / IMAGES / name, output / IMAGES / name)


def _write_only(model_folder: Path, names: Collection[str], output: Path) -> None:
    model = pycolmap.Reconstruction(model_folder)
    others = [image.image_id for image in model.images.values() if image.name not in names]
    leave_out(model, others)
    model.write(output)


def _drop_observations(model: pycolmap.Reconstruction) -> pycolmap.Reconstruction:
    """写真ごとの特徴点を落とす。学習にも表示にも使わず、家 1 軒では数百 MB になる。"""
    light = pycolmap.Reconstruction()
    images = [model.image(image_id) for image_id in model.reg_image_ids()]
    for camera_id in {image.camera_id for image in images}:
        light.add_camera_with_trivial_rig(model.camera(camera_id))
    for image in images:
        bare = pycolmap.Image(name=image.name, camera_id=image.camera_id, image_id=image.image_id)
        light.add_image_with_trivial_frame(bare, image.cam_from_world())
    for point in model.points3D.values():
        light.add_point3D(point.xyz, pycolmap.Track(), point.color)
    return light
