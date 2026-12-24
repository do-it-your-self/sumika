"""写真を、写っている物のまわりで切り取る。"""

from pathlib import Path

from PIL import Image, ImageDraw

MARGIN = 0.6
"""枠のまわりに残す広さ。枠の幅と高さに対する割合。"""
FRAME_COLOR = (255, 40, 40)


def cut_out(photo: Path, box: tuple[int, int, int, int], output: Path, longest_px: int) -> None:
    """box（左、上、右、下）の枠を描き、まわりごと切り取って、長い辺を longest_px までに縮める。"""
    left, top, right, bottom = box
    around_x, around_y = MARGIN * (right - left + 1), MARGIN * (bottom - top + 1)
    with Image.open(photo) as file:
        picture = file.convert("RGB")
    line = max(3, picture.width // 400)
    ImageDraw.Draw(picture).rectangle(box, outline=FRAME_COLOR, width=line)
    cut = picture.crop(
        (
            max(0, round(left - around_x)),
            max(0, round(top - around_y)),
            min(picture.width, round(right + 1 + around_x)),
            min(picture.height, round(bottom + 1 + around_y)),
        )
    )
    cut.thumbnail((longest_px, longest_px))
    cut.save(output, quality=88)
