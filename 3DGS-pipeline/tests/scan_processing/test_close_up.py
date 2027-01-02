from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from scan_processing.images.close_up import FRAME_COLOR, cut_out


def cut(work_dir: Path, box: tuple[int, int, int, int], longest_px: int = 1000) -> np.ndarray:
    """横 400、縦 300 の写真を切る。赤が横の位置、緑が縦の位置を表す。"""
    rows, columns = np.mgrid[:300, :400]
    photo = np.stack([columns // 2, rows // 2, np.full_like(rows, 200)], axis=2)
    Image.fromarray(photo.astype(np.uint8)).save(work_dir / "photo.png")
    cut_out(work_dir / "photo.png", box, work_dir / "cut.png", longest_px)
    with Image.open(work_dir / "cut.png") as picture:
        return np.asarray(picture).astype(int)


def test_shows_the_object_and_what_is_around_it(work_dir: Path) -> None:
    pixels = cut(work_dir, (100, 90, 199, 139))
    # 幅 100、高さ 50 の枠のまわりに、その 0.6 倍ずつ
    assert pixels.shape == (30 + 50 + 30, 60 + 100 + 60, 3)
    assert pixels[0, 0].tolist() == [40 // 2, 60 // 2, 200]
    # 枠の上の辺と、その内
    assert pixels[30, 110].tolist() == list(FRAME_COLOR)
    assert pixels[55, 110].tolist() == [150 // 2, 115 // 2, 200]


@pytest.mark.parametrize(
    ("box", "size"), [((0, 0, 99, 49), (80, 160)), ((300, 250, 399, 299), (80, 160))]
)
def test_stays_inside_the_photo(
    work_dir: Path, box: tuple[int, int, int, int], size: tuple[int, int]
) -> None:
    assert cut(work_dir, box).shape[:2] == size


def test_is_shrunk_to_the_given_size(work_dir: Path) -> None:
    assert cut(work_dir, (100, 90, 199, 139), longest_px=110).shape[:2] == (55, 110)
