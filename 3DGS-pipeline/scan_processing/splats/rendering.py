"""Splat を、写真を撮ったカメラと同じ位置から描く。"""

import tempfile
from collections.abc import Iterator, Sequence
from pathlib import Path

import numpy as np
import pycolmap

from scan_processing.other_environment import read_pictures


def render_photos(
    python: str, splat: Path, model: pycolmap.Reconstruction, names: Sequence[str]
) -> Iterator[np.ndarray]:
    """model にある写真 names と同じ位置・向き・レンズで描いた画像を、names の順に返す。

    python は、描画用の環境の Python。
    """
    images = [model.find_image_with_name(name) for name in names]
    cameras = [model.camera(image.camera_id) for image in images]
    with tempfile.TemporaryDirectory() as directory:
        views = Path(directory) / "views.npz"
        np.savez(
            views,
            world_to_camera=[image.cam_from_world().matrix() for image in images],
            lens=[camera.calibration_matrix() for camera in cameras],
            size=[(camera.width, camera.height) for camera in cameras],
        )
        shapes = [(camera.height, camera.width, 3) for camera in cameras]
        yield from read_pictures(python, "render_splat", [splat, views], shapes)
