from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from scipy import ndimage

from scan_processing.images.blur import measure_blur, measure_photo_blur


@pytest.fixture
def picture() -> np.ndarray:
    """細かい模様の画像。"""
    y, x = np.mgrid[0:90, 0:160]
    return ((x * x + 3 * x * y + 7 * y) % 251).astype(np.uint8)


def test_the_score_rises_as_the_picture_gets_blurrier(picture: np.ndarray) -> None:
    scores = [measure_blur(ndimage.gaussian_filter(picture, sigma)) for sigma in (0, 1, 2, 4)]
    assert scores == sorted(scores)
    assert scores[0] < 0.2
    assert scores[-1] > 0.5


@pytest.mark.parametrize("axis", [0, 1])
def test_a_shake_in_one_direction_counts_as_blur(picture: np.ndarray, axis: int) -> None:
    shaken = ndimage.uniform_filter1d(picture, 9, axis=axis)
    assert measure_blur(shaken) > measure_blur(picture) + 0.15


def test_an_edge_keeps_two_elevenths_of_its_steepness() -> None:
    # 段差を 11 画素でならすと、段差の両側の画素の差が 11 分の 2 になる
    corner = np.zeros((400, 400), np.uint8)
    corner[200:, 200:] = 110
    assert measure_blur(corner) == pytest.approx(2 / 11)


def test_a_flat_picture_is_blurry() -> None:
    assert measure_blur(np.full((90, 160), 128, np.uint8)) == 1


def test_grain_does_not_make_a_shaken_photo_look_sharp(work_dir: Path) -> None:
    y, x = np.mgrid[0:720, 0:960]
    pattern = 128 + 60 * np.sign(np.sin(x / 27) * np.sin(y / 27))
    noise = np.random.default_rng(0).normal(0, 1, pattern.shape)
    # 明るい所で少しぶれた写真と、暗い所で大きくぶれて、ざらつきも多い写真
    bright = (ndimage.gaussian_filter(pattern, 3) + 4 * noise).clip(0, 255).astype(np.uint8)
    dark = (ndimage.gaussian_filter(pattern, 9) + 8 * noise).clip(0, 255).astype(np.uint8)
    Image.fromarray(bright).save(work_dir / "bright.png")
    Image.fromarray(dark).save(work_dir / "dark.png")
    assert measure_blur(dark) < measure_blur(bright)
    assert measure_photo_blur(work_dir / "dark.png") > measure_photo_blur(work_dir / "bright.png")
