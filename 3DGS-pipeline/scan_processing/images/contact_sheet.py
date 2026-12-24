"""何枚もの写真を縮めて並べ、1 枚の画像にする。"""

from collections.abc import Sequence
from pathlib import Path

from PIL import Image, ImageOps

COLUMNS = 4
CELL = (480, 360)


def make_contact_sheet(photos: Sequence[Path], output: Path) -> None:
    """左上から右へ、photos の順に並べる。"""
    width, height = CELL
    rows = -(-len(photos) // COLUMNS)
    sheet = Image.new("RGB", (COLUMNS * width, rows * height))
    for number, path in enumerate(photos):
        row, column = divmod(number, COLUMNS)
        with Image.open(path) as photo:
            small = ImageOps.pad(photo.convert("RGB"), CELL)
        sheet.paste(small, (column * width, row * height))
    sheet.save(output, quality=90)
