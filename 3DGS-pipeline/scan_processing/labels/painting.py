"""1 枚の写真で見つかった切り抜きを重ねて、画素ごとに名前を 1 つに決める。"""

from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Mask:
    label_id: int
    is_surface: bool
    """壁や床のような面か。"""
    score: float
    pixels: np.ndarray
    """写っている画素が True の、写真と同じ大きさの表。"""


def paint_masks(masks: Iterable[Mask], shape: tuple[int, int]) -> np.ndarray:
    """画素ごとの名前の番号。どの切り抜きにも入らない画素は 0。

    重なった所には、面より物を、物どうしでは小さい物を残す。机の上の物や、壁の窓に、机や壁の名前が
    付かないようにするため。面どうしでは、点数の高いほうを残す。
    """
    painted = np.zeros(shape, np.uint8)
    for mask in sorted(masks, key=_order):
        painted[mask.pixels] = mask.label_id
    return painted


def _order(mask: Mask) -> tuple[bool, float]:
    """先に塗る順。あとから塗ったものが残る。"""
    if mask.is_surface:
        return False, mask.score
    return True, -np.count_nonzero(mask.pixels)
