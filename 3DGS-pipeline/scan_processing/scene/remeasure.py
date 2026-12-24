"""一部しか測れていない窓とドアの寸法を、写真の切り抜きから測り直す。"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np

from scan_processing.labels.box_segmentation import Box
from scan_processing.scene.openings import measure_box as measure_splats
from scan_processing.scene.photo_measure import (
    Extent,
    View,
    Wall,
    find_near,
    find_wall,
    measure_box,
    measure_mask,
    reaches_border,
    stand_on,
)

MIN_SHARED_SPLATS = 200
"""どの写真にも写っている壁の粒がこれより少なければ、どれかに写っている粒を全部使う。"""
MIN_SOFTNESS_M = 0.02
SUNKEN_M = 0.2
"""下端がこれより床の下に出たら、壁の面を取り違えているとみなす。"""
USUAL_SIZES_M = {"window": ((0.2, 4.0), (0.2, 4.0)), "door": ((0.5, 4.0), (1.5, 2.6))}
"""幅と高さの範囲。外れたら、測り間違えたとみなす。"""


@dataclass(frozen=True)
class Outline:
    """写真 1 枚に写った、窓やドアの形。"""

    view: View
    mask: np.ndarray
    box: Box | None = None
    """mask に全体が入っていないときの、全体を囲む枠（左、上、右、下）。"""

    def region(self) -> np.ndarray:
        if self.box is None:
            return self.mask
        left, top, right, bottom = self.box
        region = np.zeros_like(self.mask)
        region[top : bottom + 1, left : right + 1] = True
        return region

    def measure(self, wall: Wall) -> Extent | None:
        if self.box is None:
            return measure_mask(self.view, self.mask, wall)
        return measure_box(self.view, self.box, wall)


@dataclass(frozen=True)
class Remeasured:
    extent: Extent
    softness_m: float
    """写真どうしの違い。"""
    photos: tuple[int, ...]
    """寸法に使った写真の、outlines での番号。"""
    is_cut_off: bool
    """どの写真でも端が切れていて、実際はこれより大きいか。"""
    is_usual: bool
    """窓やドアとしてありうる寸法か。"""


def remeasure(
    kind: Literal["window", "door"],
    outlines: Sequence[Outline],
    points: np.ndarray,
    opening: np.ndarray,
    floor_m: float | None,
) -> Remeasured | None:
    """points は全部の粒、opening は窓やドアの粒の位置。floor_m は、立っている床の高さ。

    どの写真も壁を斜めから見すぎていれば None。
    """
    wall = _find_wall(outlines, find_near(points, opening), opening)
    measured = {}
    for number, outline in enumerate(outlines):
        extent = outline.measure(wall)
        if extent is None:
            continue
        if kind == "door" and floor_m is not None and extent.bottom_m < floor_m - SUNKEN_M:
            extent = stand_on(outline.view, extent, floor_m)
        measured[number] = extent
    if not measured:
        return None
    whole = [number for number in measured if not reaches_border(outlines[number].region())]
    used = whole or [*measured]
    sizes = np.array([[measured[n].width_m, measured[n].bottom_m, measured[n].top_m] for n in used])
    extent = Extent(*sizes.mean(axis=0).tolist())
    return Remeasured(
        extent=extent,
        softness_m=max(MIN_SOFTNESS_M, float(np.ptp(sizes, axis=0).max()) / 2),
        photos=tuple(used),
        is_cut_off=not whole,
        is_usual=_is_usual(kind, extent, floor_m),
    )


def _find_wall(outlines: Sequence[Outline], near: np.ndarray, opening: np.ndarray) -> Wall:
    seen = Counter()
    for outline in outlines:
        seen.update(outline.view.find_around(outline.region(), near).tolist())
    shared = [number for number, photos in seen.items() if photos == len(outlines)]
    if len(shared) < MIN_SHARED_SPLATS:
        shared = [*seen]
    box = measure_splats(opening)
    center = np.mean([outline.view.center for outline in outlines], axis=0)
    wall = find_wall(near[sorted(shared)], box.center - center)
    if wall is None:
        return Wall(box.center, box.axes[2])
    return wall


def _is_usual(kind: str, extent: Extent, floor_m: float | None) -> bool:
    (narrow, wide), (low, high) = USUAL_SIZES_M[kind]
    if not (narrow <= extent.width_m <= wide and low <= extent.height_m <= high):
        return False
    return floor_m is None or extent.bottom_m >= floor_m - SUNKEN_M
