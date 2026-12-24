from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from scan_processing.images.contact_sheet import CELL, COLUMNS, make_contact_sheet


def test_puts_the_photos_in_order_from_the_top_left(work_dir: Path) -> None:
    """横長の写真も縦長の写真も、切らずに 1 マスに収める。"""
    shades = [40, 80, 120, 160, 200]
    photos = []
    for number, shade in enumerate(shades):
        size = [(960, 540), (540, 960)][number % 2]
        photos.append(work_dir / f"{number}.png")
        Image.new("RGB", size, (shade, shade, shade)).save(photos[-1])
    make_contact_sheet(photos, work_dir / "sheet.jpg")
    width, height = CELL
    with Image.open(work_dir / "sheet.jpg") as sheet:
        assert sheet.size == (COLUMNS * width, 2 * height)
        pixels = np.asarray(sheet.convert("L")).astype(int)
    for number, shade in enumerate(shades):
        row, column = divmod(number, COLUMNS)
        cell = pixels[row * height : (row + 1) * height, column * width : (column + 1) * width]
        assert abs(cell[height // 2, width // 2] - shade) < 4
        # 余った所は黒い
        assert cell[2, 2] < 4
    assert pixels[height:, width:].max() < 4


@pytest.mark.parametrize(("count", "rows"), [(1, 1), (COLUMNS, 1), (COLUMNS + 1, 2)])
def test_there_is_no_empty_row(work_dir: Path, count: int, rows: int) -> None:
    Image.new("RGB", (48, 36)).save(work_dir / "photo.png")
    make_contact_sheet([work_dir / "photo.png"] * count, work_dir / "sheet.jpg")
    with Image.open(work_dir / "sheet.jpg") as sheet:
        assert sheet.size == (COLUMNS * CELL[0], rows * CELL[1])
