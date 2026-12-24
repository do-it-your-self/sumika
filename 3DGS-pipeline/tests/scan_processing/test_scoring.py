from collections.abc import Iterator, Sequence
from pathlib import Path

import numpy as np
import pycolmap
import pytest
from PIL import Image

from scan_processing.training import scoring
from scan_processing.training.scoring import measure_psnr, measure_ssim, score_splat
from tests.camera_models import PINHOLE, look_from, make_model

RANDOM = np.random.default_rng(0)
PHOTO = RANDOM.integers(0, 256, (20, 24, 3)).astype(np.uint8)


def test_psnr_tells_how_small_the_difference_is() -> None:
    dark = np.full((20, 24, 3), 100, np.uint8)
    # 0 から 1 の明るさで 0.1 だけ違うと、20 dB になる
    assert measure_psnr(dark, dark + 25.5) == pytest.approx(20)
    assert measure_psnr(dark, dark) == pytest.approx(120)


def test_ssim_is_the_average_over_small_windows() -> None:
    picture = np.clip(PHOTO * 0.7 + RANDOM.normal(20, 30, PHOTO.shape), 0, 255).astype(np.uint8)
    a, b = (np.dot(image, [0.299, 0.587, 0.114]) / 255 for image in (PHOTO, picture))
    values = []
    for row in range(20 - 6):
        for column in range(24 - 6):
            x, y = (image[row : row + 7, column : column + 7].ravel() for image in (a, b))
            [[spread_x, shared], [_, spread_y]] = np.cov(x, y, bias=True)
            light = (2 * x.mean() * y.mean() + 1e-4) / (x.mean() ** 2 + y.mean() ** 2 + 1e-4)
            values.append(light * (2 * shared + 9e-4) / (spread_x + spread_y + 9e-4))
    assert measure_ssim(PHOTO, picture) == pytest.approx(np.mean(values))
    assert measure_ssim(PHOTO, PHOTO) == pytest.approx(1)


def test_scores_the_named_photos_with_and_without_their_brightness(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 3 枚とも、Splat は 100 の明るさで描く。3 枚目は採点に使わない
    brightness = {"000030.jpg": 120, "000060.jpg": 80, "000090.jpg": 0}
    (work_dir / "images").mkdir()
    size = (PINHOLE.width, PINHOLE.height)
    for name, value in brightness.items():
        Image.new("RGB", size, (value,) * 3).save(work_dir / "images" / name)
    (work_dir / "sparse" / "0").mkdir(parents=True)
    make_model({name: look_from([0, 0, 0]) for name in brightness}).write(work_dir / "sparse" / "0")

    def draw(
        _python: str, splat: Path, model: pycolmap.Reconstruction, names: Sequence[str]
    ) -> Iterator[np.ndarray]:
        assert splat == Path("splat.ply")
        assert {image.name for image in model.images.values()} == brightness.keys()
        for _ in names:
            yield np.full((PINHOLE.height, PINHOLE.width, 3), 100, np.uint8)

    monkeypatch.setattr(scoring, "render_photos", draw)
    gains = {"000030.jpg": np.array([1.2] * 3), "000060.jpg": np.array([1.0] * 3)}
    score = score_splat("python", Path("splat.ply"), work_dir, ["000030.jpg", "000060.jpg"], gains)
    unmatched = -20 * np.log10(20 / 255)
    assert score.photos == 2
    assert score.psnr_db == pytest.approx(unmatched, abs=0.001)
    assert score.matched_psnr_db == pytest.approx((120 + unmatched) / 2, abs=0.001)
    assert score.ssim < score.matched_ssim < 1
