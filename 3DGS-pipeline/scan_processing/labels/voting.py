"""写真ごとの切り抜きから、Splat の粒 1 つずつに名前を付ける。"""

from collections.abc import Iterable, Sequence

import numpy as np
import pycolmap

from scan_processing.labels.visibility import find_seen
from scan_processing.parallel import map_in_threads


def count_votes(
    points: np.ndarray,
    views: Iterable[tuple[pycolmap.Image, pycolmap.Camera, np.ndarray]],
    label_ids: Sequence[int],
    *,
    depth_m: float,
) -> np.ndarray:
    """粒ごとに、label_ids のそれぞれの名前に見えた写真の数を数える。

    points は粒の位置で、撮影位置と同じ座標。views は、写真と、カメラと、画素ごとの名前の番号。
    depth_m は、find_seen に渡す奥行き。
    """
    votes = np.zeros((len(points), len(label_ids)), np.uint16)
    column_of = np.full(256, -1)
    column_of[list(label_ids)] = range(len(label_ids))

    def look(view: tuple[pycolmap.Image, pycolmap.Camera, np.ndarray]) -> tuple[np.ndarray, ...]:
        image, camera, painted = view
        seen, rows, columns = find_seen(points, image, camera, depth_m)
        labels = column_of[painted[rows, columns]]
        named = labels >= 0
        return seen[named], labels[named]

    for seen, labels in map_in_threads(look, views):
        # 1 枚の写真に、同じ粒は 1 回しか出てこない
        votes[seen, labels] += 1
    return votes


def choose_labels(
    votes: np.ndarray, label_ids: Sequence[int], *, min_votes: int, min_share: float
) -> np.ndarray:
    """粒ごとに、一番多く見えた名前の番号を返す。決められない粒は 0。

    名前の付いた写真が min_votes 枚より少ない粒と、一番多い名前でも min_share（0〜1）に届かない粒は
    決めない。
    """
    total = votes.sum(axis=1)
    most = votes.max(axis=1)
    is_sure = (total >= min_votes) & (most >= min_share * total)
    return np.where(is_sure, np.array(label_ids)[votes.argmax(axis=1)], 0).astype(np.uint8)
