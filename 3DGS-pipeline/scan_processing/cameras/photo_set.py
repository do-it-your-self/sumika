"""レンズのゆがみを取った写真と、その撮影位置の一式。

images/ に写真を、sparse/0/ に COLMAP の形で撮影位置を置く。
"""

import os
import tempfile
from collections.abc import Collection, Sequence
from pathlib import Path

import numpy as np
import pycolmap

from scan_processing.cameras.colmap import leave_out, run_colmap
from scan_processing.video.selection import ScoredFrame

IMAGES = "images"
MODEL = "sparse/0"
# 採点には、くっきりしたほうから SHARP_SHARE の写真だけを、間を空けて使う
SHARP_SHARE = 0.75
FIRST_HELD_OUT = 8
HELD_OUT_EVERY = 16


def undistort_photos(
    colmap: str, model: Path, photos: Path, names: Collection[str], output: Path, quality: int
) -> set[str]:
    """names のうち位置の決まっている写真のゆがみを取り、output に一式を書く。写真の名前を返す。"""
    with tempfile.TemporaryDirectory(dir=output.parent) as directory:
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


def choose_held_out(frames: Sequence[ScoredFrame]) -> list[ScoredFrame]:
    """学習に使わずに、学習の結果の採点に使う写真を選ぶ。"""
    limit = np.quantile([frame.blur for frame in frames], SHARP_SHARE)
    sharp = [frame for frame in frames if frame.blur <= limit]
    return sharp[FIRST_HELD_OUT::HELD_OUT_EVERY]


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
