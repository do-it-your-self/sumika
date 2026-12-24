"""写真を、写っている物のまわりで切り取る。"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

MARGIN = 0.6
"""枠のまわりに残す広さ。枠の幅と高さに対する割合。"""
FRAME_COLOR = (255, 40, 40)
MASK_COLOR = (40, 200, 60)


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


@dataclass(frozen=True)
class Cut:
    """写真の一部を切り取り、大きさを変えた画像。"""

    left: int
    top: int
    """写真のどこから切り取ったか。"""
    scale_x: float
    scale_y: float
    """画像の 1 画素が、写真の何画素か。"""
    width: int
    height: int

    def place(self, box: Sequence[int]) -> tuple[int, int, int, int]:
        """写真の枠（左、上、右、下）が、画像のどこにあるか。"""
        left, top, right, bottom = box
        return (
            round((left - self.left) / self.scale_x),
            round((top - self.top) / self.scale_y),
            min(self.width - 1, round((right - self.left) / self.scale_x)),
            min(self.height - 1, round((bottom - self.top) / self.scale_y)),
        )


def cut_wide(photo: Path, box: Sequence[int], output: Path, longest_px: int) -> Cut:
    """box のまわりを、box の長いほうの辺の分だけ残して切り取り、長い辺を longest_px までに縮める。

    box が窓やドアの一部でも、全体が入る広さ。
    """
    left, top, right, bottom = box
    around = max(right - left, bottom - top) + 1
    with Image.open(photo) as file:
        picture = file.convert("RGB")
    left, top = max(0, left - around), max(0, top - around)
    right = min(picture.width, right + 1 + around)
    bottom = min(picture.height, bottom + 1 + around)
    cut = picture.crop((left, top, right, bottom))
    cut.thumbnail((longest_px, longest_px))
    cut.save(output, quality=95)
    return Cut(
        left=left,
        top=top,
        scale_x=(right - left) / cut.width,
        scale_y=(bottom - top) / cut.height,
        width=cut.width,
        height=cut.height,
    )


def show_mask(picture: Path, mask: np.ndarray, box: Sequence[int], output: Path) -> None:
    """picture の、mask の所に色を重ね、box の枠を描く。"""
    with Image.open(picture) as file:
        shown = np.array(file.convert("RGB"))
    shown[mask] = (0.55 * shown[mask] + 0.45 * np.array(MASK_COLOR)).round()
    marked = Image.fromarray(shown)
    ImageDraw.Draw(marked).rectangle(tuple(box), outline=FRAME_COLOR, width=2)
    marked.save(output, quality=88)
