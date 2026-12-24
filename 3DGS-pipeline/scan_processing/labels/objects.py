"""同じ名前の付いた粒を、離れているかどうかで、1 つずつの物に分ける。"""

from collections.abc import Collection

import numpy as np
from scipy.sparse import coo_array
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from scan_processing.labels.files import Box, SplatObject

BOX_PERCENTILES = (2, 98)
"""物が入る範囲を、粒の何 % から何 % までとするか。離れた所に浮いた数粒で、範囲が広がらない。"""


def split_objects(
    points: np.ndarray,
    labels: np.ndarray,
    object_labels: Collection[int],
    *,
    gap_m: float,
    min_splats: int,
) -> tuple[np.ndarray, list[SplatObject]]:
    """粒ごとの物の番号と、物の一覧を返す。

    object_labels は、物に分ける名前の番号（壁や床は、分けない）。空間を gap_m の升目に区切り、粒の
    入った升目が隣り合っていれば、1 つの物とする。粒が min_splats より少ないものは、物にしない。
    物の番号は、名前の順、同じ名前の中では粒の多い順に、1 から付ける。
    """
    numbers = np.zeros(len(points), np.uint16)
    objects = []
    for label in sorted(object_labels):
        [members] = np.nonzero(labels == label)
        if len(members) < min_splats:
            continue
        groups = _group(points[members], gap_m)
        sizes = np.bincount(groups)
        for group in np.argsort(-sizes, kind="stable"):
            if sizes[group] < min_splats:
                break
            inside = members[groups == group]
            number = len(objects) + 1
            numbers[inside] = number
            objects.append(describe_object(number, label, points[inside]))
    return numbers, objects


def describe_object(number: int, label: int, points: np.ndarray) -> SplatObject:
    corners = np.percentile(points, BOX_PERCENTILES, axis=0).round(3).tolist()
    box = Box(min=corners[0], max=corners[1])
    return SplatObject(id=number, label=label, splats=len(points), box=box)


def _group(points: np.ndarray, gap_m: float) -> np.ndarray:
    """粒ごとの、まとまりの番号。"""
    cells = np.floor(points / gap_m).astype(int)
    filled, cell_of = np.unique(cells, axis=0, return_inverse=True)
    # 面だけでなく、辺や角で接する升目も、隣とする
    pairs = cKDTree(filled).query_pairs(1.5, p=np.inf, output_type="ndarray")
    links = coo_array((np.ones(len(pairs), bool), pairs.T), shape=(len(filled), len(filled)))
    _, group_of = connected_components(links, directed=False)
    return group_of[cell_of]
