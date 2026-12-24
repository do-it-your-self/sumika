from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from scan_processing.images.close_up import FRAME_COLOR, cut_out, cut_wide, show_mask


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


def test_a_wide_cut_has_room_for_the_whole_opening(work_dir: Path) -> None:
    rows, columns = np.mgrid[:300, :400]
    photo = np.stack([columns // 2, rows // 2, np.full_like(rows, 200)], axis=2)
    Image.fromarray(photo.astype(np.uint8)).save(work_dir / "photo.png")
    box = (150, 90, 249, 139)
    # 幅 100、高さ 50 の枠のまわりに、100 ずつ。上は写真の端まで
    whole = cut_wide(work_dir / "photo.png", box, work_dir / "cut.png", 1000)
    assert (whole.left, whole.top, whole.width, whole.height) == (50, 0, 300, 240)
    assert whole.place(box) == (100, 90, 199, 139)
    small = cut_wide(work_dir / "photo.png", box, work_dir / "small.png", 150)
    assert (small.width, small.height, small.scale_x, small.scale_y) == (150, 120, 2, 2)
    assert small.place((150, 90, 349, 239)) == (50, 45, 149, 119)
    with Image.open(work_dir / "small.png") as picture:
        assert picture.size == (150, 120)
        assert picture.getpixel((50, 45)) == pytest.approx((150 // 2, 90 // 2, 200), abs=2)


def test_the_mask_is_shown_in_color(work_dir: Path) -> None:
    Image.new("RGB", (40, 30), (100, 100, 100)).save(work_dir / "cut.png")
    mask = np.zeros((30, 40), bool)
    mask[10:20, 10:20] = True
    show_mask(work_dir / "cut.png", mask, (5, 5, 30, 25), work_dir / "shown.png")
    with Image.open(work_dir / "shown.png") as picture:
        assert picture.getpixel((15, 15)) == (73, 145, 82)
        assert picture.getpixel((25, 15)) == (100, 100, 100)
        assert picture.getpixel((5, 15)) == FRAME_COLOR
