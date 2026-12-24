"""2 回目の学習に使う一式を作る。明るさをそろえた写真に、直した目の高さの画面を加える。"""

import os
from collections.abc import Mapping, Sequence
from itertools import count
from pathlib import Path

import numpy as np
import pycolmap
from PIL import Image

from scan_processing.cameras.photo_set import IMAGES, MODEL
from scan_processing.images.blur import measure_photo_blur
from scan_processing.images.jpeg import write_jpeg
from scan_processing.parallel import map_in_threads
from scan_processing.training.exposure import match_brightness


def choose_sharp(pictures: Path, max_blur: float) -> list[Path]:
    """直した画面から、くっきりしたものを選ぶ。うまく直せなかった画面は、ぼやけている。"""
    paths = sorted(pictures.iterdir())
    blurs = map_in_threads(measure_photo_blur, paths)
    return [path for path, blur in zip(paths, blurs, strict=True) if blur <= max_blur]


def make_second_set(
    photo_set: Path,
    gains: Mapping[str, np.ndarray],
    views: pycolmap.Reconstruction,
    pictures: Sequence[Path],
    output: Path,
    *,
    repeats: int,
    quality: int,
) -> None:
    """views は、画面を描いた視点。pictures は、そのうち使う画面のファイル。

    同じ画面を repeats 枚ずつ入れて、学習で使われる回数を増やす。
    """
    images = output / IMAGES
    images.mkdir(parents=True)

    def match(path: Path) -> None:
        with Image.open(path) as photo:
            matched = match_brightness(np.asarray(photo.convert("RGB")), gains[path.name])
        write_jpeg(images / path.name, matched, quality)

    def convert(path: Path) -> None:
        first, *others = _name_copies(path, repeats)
        with Image.open(path) as picture:
            write_jpeg(images / first, np.asarray(picture.convert("RGB")), quality)
        for name in others:
            os.link(images / first, images / name)

    for _ in map_in_threads(match, (photo_set / IMAGES).iterdir()):
        pass
    for _ in map_in_threads(convert, pictures):
        pass

    model = pycolmap.Reconstruction(photo_set / MODEL)
    [camera] = views.cameras.values()
    camera_id = max(model.cameras) + 1
    size = {"width": camera.width, "height": camera.height}
    model.add_camera_with_trivial_rig(
        pycolmap.Camera(camera_id=camera_id, model=camera.model_name, params=camera.params, **size)
    )
    image_ids = count(max(model.images) + 1)
    for path in pictures:
        pose = views.find_image_with_name(path.name).cam_from_world()
        for name in _name_copies(path, repeats):
            image = pycolmap.Image(name=name, camera_id=camera_id, image_id=next(image_ids))
            model.add_image_with_trivial_frame(image, pose)
    (output / MODEL).mkdir(parents=True)
    model.write(output / MODEL)


def _name_copies(picture: Path, repeats: int) -> list[str]:
    return [f"{picture.stem}_{number}.jpg" for number in range(repeats)]
