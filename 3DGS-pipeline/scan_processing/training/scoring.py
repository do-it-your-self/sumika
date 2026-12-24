"""学習に使わなかった写真と見比べて、Splat のできばえに点を付ける。"""

from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np
import pycolmap
from PIL import Image
from pydantic import BaseModel
from scipy import ndimage

from scan_processing.cameras.photo_set import IMAGES, MODEL
from scan_processing.parallel import map_in_threads
from scan_processing.splats.rendering import render_photos
from scan_processing.training.exposure import match_brightness

# 明るさの感じ方に合わせた、赤・緑・青の重み
LUMINANCE = np.array([0.299, 0.587, 0.114])
# SSIM（Wang ほか、2004）で使う、決まった値
WINDOW = 7
STABILIZERS = (0.01**2, 0.03**2)


class SplatScore(BaseModel, frozen=True):
    """写真との近さの平均。どれも、大きいほど近い。"""

    photos: int
    """見比べた写真の枚数。"""
    psnr_db: float
    ssim: float
    matched_psnr_db: float
    """写真ごとの明るさの差をならしてから比べた値。"""
    matched_ssim: float


def score_splat(
    python: str, splat: Path, photo_set: Path, names: Sequence[str], gains: Mapping[str, np.ndarray]
) -> SplatScore:
    model = pycolmap.Reconstruction(photo_set / MODEL)

    def compare(pair: tuple[str, np.ndarray]) -> tuple[float, ...]:
        name, picture = pair
        with Image.open(photo_set / IMAGES / name) as file:
            photo = np.asarray(file.convert("RGB"))
        matched = match_brightness(photo, gains[name])
        return (
            measure_psnr(photo, picture),
            measure_ssim(photo, picture),
            measure_psnr(matched, picture),
            measure_ssim(matched, picture),
        )

    pictures = render_photos(python, splat, model, names)
    scores = np.array([*map_in_threads(compare, zip(names, pictures, strict=True))])
    psnr, ssim, matched_psnr, matched_ssim = scores.mean(axis=0).round(4).tolist()
    return SplatScore(
        photos=len(names),
        psnr_db=psnr,
        ssim=ssim,
        matched_psnr_db=matched_psnr,
        matched_ssim=matched_ssim,
    )


def measure_psnr(photo: np.ndarray, picture: np.ndarray) -> float:
    """画素の値の差の小ささ。"""
    error = np.mean((photo / 255 - picture / 255) ** 2)
    return float(-10 * np.log10(max(error, 1e-12)))


def measure_ssim(photo: np.ndarray, picture: np.ndarray) -> float:
    """模様の似ている度合い。同じなら 1 になる。"""
    a, b = photo @ LUMINANCE / 255, picture @ LUMINANCE / 255
    mean_a, mean_b = _average(a), _average(b)
    spread = _average(a * a) - mean_a**2 + _average(b * b) - mean_b**2
    shared = _average(a * b) - mean_a * mean_b
    c1, c2 = STABILIZERS
    similar = (2 * mean_a * mean_b + c1) * (2 * shared + c2)
    return float(np.mean(similar / ((mean_a**2 + mean_b**2 + c1) * (spread + c2))))


def _average(values: np.ndarray) -> np.ndarray:
    """WINDOW 画素四方の平均。窓が画像からはみ出す縁は捨てる。"""
    edge = WINDOW // 2
    return ndimage.uniform_filter(values, WINDOW)[edge:-edge, edge:-edge]
