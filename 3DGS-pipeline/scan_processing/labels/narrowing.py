"""粒の名前と物のうち、使わないものを外す。粒は消さない。"""

from collections.abc import Collection, Sequence
from dataclasses import replace
from typing import Any

import numpy as np

from scan_processing.labels.files import LabeledSplats, SplatObject
from scan_processing.labels.objects import describe_object

type Corner = tuple[float, float]
"""地面の上の位置。ブラウザーの座標の x と z。"""


def keep_inside(
    splats: LabeledSplats, points: np.ndarray, corners: Sequence[Corner], *, min_splats: int
) -> LabeledSplats:
    """corners で囲んだ範囲の外にある粒の、名前と物の番号を外す。

    points は粒の位置で、ブラウザーの座標。範囲の内に残った粒が min_splats より少ない物は、物では
    なくす（粒の名前は残す）。範囲の境で切れた物は、残った粒で測り直す。
    """
    inside = is_inside(points[:, [0, 2]], corners)
    labels = np.where(inside, splats.labels, 0).astype(splats.labels.dtype)
    numbers = np.where(inside, splats.objects, 0).astype(splats.objects.dtype)
    left = np.bincount(numbers, minlength=len(splats.table.objects) + 1)
    objects = []
    for each in splats.table.objects:
        if left[each.id] < min_splats:
            numbers[numbers == each.id] = 0
        elif left[each.id] < each.splats:
            objects.append(describe_object(each.id, each.label, points[numbers == each.id]))
        else:
            objects.append(each)
    method = {
        "corners": [list(corner) for corner in corners],
        "splats_outside": int(np.count_nonzero(~inside)),
    }
    return _replace(splats, labels, numbers, objects, {"land": method})


def is_inside(places: np.ndarray, corners: Sequence[Corner]) -> np.ndarray:
    """places のそれぞれが、corners を順に結んだ多角形の内にあるか。"""
    x, z = places.T
    inside = np.zeros(len(places), bool)
    for (x0, z0), (x1, z1) in zip(corners, [*corners[1:], corners[0]], strict=True):
        # 横に伸ばした線が、多角形の辺と奇数回交わるなら内
        crosses = (z0 > z) != (z1 > z)
        inside[crosses] ^= x[crosses] < x0 + (z[crosses] - z0) * (x1 - x0) / (z1 - z0)
    return inside


def measure_area(corners: Sequence[Corner]) -> float:
    """corners を順に結んだ多角形の広さ（m²）。"""
    x, z = np.array(corners).T
    return float(abs(x @ np.roll(z, -1) - z @ np.roll(x, -1)) / 2)


def keep_objects(splats: LabeledSplats, kept: Collection[int]) -> LabeledSplats:
    """kept に番号の無い物をなくし、その粒の名前も外す。"""
    objects = [each for each in splats.table.objects if each.id in kept]
    removed = [each.id for each in splats.table.objects if each.id not in kept]
    is_removed = np.isin(splats.objects, removed)
    labels = np.where(is_removed, 0, splats.labels).astype(splats.labels.dtype)
    numbers = np.where(is_removed, 0, splats.objects).astype(splats.objects.dtype)
    return _replace(splats, labels, numbers, objects, {"review": {"objects_removed": removed}})


def _replace(
    splats: LabeledSplats,
    labels: np.ndarray,
    numbers: np.ndarray,
    objects: list[SplatObject],
    method: dict[str, Any],
) -> LabeledSplats:
    table = splats.table.model_copy(
        update={"objects": objects, "method": {**splats.table.method, **method}}
    )
    return replace(splats, labels=labels, objects=numbers, table=table)
