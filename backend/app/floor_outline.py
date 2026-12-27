"""床の上に描いた形。点は、家の座標の x と z（メートル）。"""

from collections.abc import Sequence
from itertools import pairwise
from typing import Annotated

from pydantic import Field, FiniteFloat

FloorPoint = tuple[FiniteFloat, FiniteFloat]
FloorOutline = Annotated[
    list[FloorPoint],
    Field(
        min_length=3, description="床の形の角。x と z（メートル）を、まわりに沿った順に並べたもの"
    ),
]


def is_inside(outline: Sequence[Sequence[float]], x: float, z: float) -> bool:
    """点から x の大きい方へ伸ばした線が、まわりの線と奇数回交わるか。"""
    inside = False
    for (x1, z1), (x2, z2) in pairwise([*outline, outline[0]]):
        if (z1 > z) != (z2 > z) and x < x1 + (z - z1) / (z2 - z1) * (x2 - x1):
            inside = not inside
    return inside


def middle_of(outline: Sequence[Sequence[float]]) -> tuple[float, float]:
    """形を囲む長方形の真ん中。"""
    xs, zs = zip(*outline, strict=True)
    return (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2
