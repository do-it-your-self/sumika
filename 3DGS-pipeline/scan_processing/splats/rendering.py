"""Splat を、写真を撮ったカメラと同じ位置から描く。"""

import math
import tempfile
from collections.abc import Iterator, Sequence
from pathlib import Path

import numpy as np
import pycolmap

from scan_processing.programs import open_output

PROGRAM = "scan_processing.gpu_programs.render_splat"
CODE_DIR = Path(__file__).parents[2]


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
        with open_output([python, "-m", PROGRAM, splat, views], cwd=CODE_DIR) as stream:
            for camera in cameras:
                shape = (camera.height, camera.width, 3)
                data = stream.read(math.prod(shape))
                if len(data) < math.prod(shape):
                    return  # 途中で終わった。open_output が理由を出す
                yield np.frombuffer(data, np.uint8).reshape(shape)
