"""写真ごとの明るさの差を測る。

カメラは、写っている物に合わせて明るさを変えるので、同じ壁でも、写真によって明るさが違う。
Splat は 1 つの明るさしか持てず、全部の写真の間くらいになるので、それと比べて差を求める。
"""

import csv
from collections.abc import Iterator, Mapping
from pathlib import Path

import numpy as np
import pycolmap
from PIL import Image

from scan_processing.cameras.photo_set import IMAGES, MODEL
from scan_processing.parallel import map_in_threads
from scan_processing.splats.rendering import render_photos

COLORS = ("red", "green", "blue")
LONG_SIDE = 480
# これより暗い画素と明るい画素は、値がつぶれていて比べられない
DARKEST, BRIGHTEST = 10, 245
MIN_USABLE_SHARE = 0.01


def measure_gains(python: str, splat: Path, photo_set: Path) -> Iterator[tuple[str, np.ndarray]]:
    """写真の名前と、写真の明るさが Splat の何倍かを、赤・緑・青の順に返す。"""
    model = pycolmap.Reconstruction(photo_set / MODEL)
    for camera in model.cameras.values():
        camera.rescale(LONG_SIDE / max(camera.width, camera.height))
    names = sorted(image.name for image in model.images.values())
    pictures = render_photos(python, splat, model, names)
    paths = [photo_set / IMAGES / name for name in names]
    gains = map_in_threads(_compare, zip(paths, pictures, strict=True))
    yield from zip(names, gains, strict=True)


def _compare(pair: tuple[Path, np.ndarray]) -> np.ndarray:
    path, picture = pair
    height, width, _ = picture.shape
    with Image.open(path) as photo:
        small = photo.convert("RGB").resize((width, height), Image.Resampling.BOX)
    return measure_gain(np.asarray(small), picture)


def measure_gain(photo: np.ndarray, picture: np.ndarray) -> np.ndarray:
    """picture は、photo と同じ位置から描いた画像。"""
    both = np.concatenate([photo, picture], axis=2)
    usable = (both.min(axis=2) >= DARKEST) & (both.max(axis=2) <= BRIGHTEST)
    if usable.mean() < MIN_USABLE_SHARE:
        return np.ones(len(COLORS))
    # 形が合っていない所に引きずられないように、真ん中の値を使う
    return np.median(photo[usable] / picture[usable], axis=0)


def match_brightness(photo: np.ndarray, gain: np.ndarray) -> np.ndarray:
    """写真の明るさを、Splat に合わせる。"""
    return np.clip(photo / gain, 0, 255).round().astype(np.uint8)


def write_gains(path: Path, gains: Mapping[str, np.ndarray]) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["photo", *COLORS])
        writer.writerows([name, *gain.round(4).tolist()] for name, gain in gains.items())


def read_gains(path: Path) -> dict[str, np.ndarray]:
    with path.open(encoding="utf-8", newline="") as file:
        return {
            row["photo"]: np.array([float(row[color]) for color in COLORS])
            for row in csv.DictReader(file)
        }
