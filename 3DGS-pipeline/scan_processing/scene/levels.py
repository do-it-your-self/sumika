"""床の段（外の地面と、家の中の床）を見つけ、物をその上に置く。

座標は、y が上を向く、ブラウザーの座標。
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import pycolmap
from scipy.spatial import cKDTree

from scan_processing.cameras.ground import find_ground
from scan_processing.splats.web import turn_over

# 立ち止まって撮った所ばかりを数えないように、歩いた距離で等しく取る
STEP_M = 0.2
RISE_M = 0.3
SAME_HEIGHT_M = 0.1
"""これより高さの差が小さい足元は、同じ段にいるとみなす。"""
MIN_STEPS = 40
"""同じ高さの足元がこれより少なければ、階段の途中などで、段ではないとみなす。"""
APART_M = 0.3
"""段と段の高さは、これより離れている。"""
AROUND_LEVEL_M = 0.15
SURROUNDINGS_M = 1.0
"""段の種類は、歩いた所からこの距離までの粒の名前で決める。"""
OUTDOOR_NAMES = {"ground", "lawn"}
INDOOR_NAMES = {"floor", "rug", "deck"}
MIN_PLANE_SPLATS = 100
MIN_AROUND_SPLATS = 20
"""まわりの床と地面の粒がこれより少なければ、外か家の中かは分からないとする。"""
STANDING_GAP_M = 0.2
"""物の下端がこれだけ床にもぐっていても、その床の上にあるとみなす。"""


@dataclass(frozen=True)
class Level:
    height_m: float
    spread_m: float
    """足元の高さの、height_m からの差の中央値。"""
    steps: np.ndarray
    """この段にあった足元の位置。"""


@dataclass(frozen=True)
class Surroundings:
    """段のまわりの、地面や床の粒。"""

    outdoor: np.ndarray
    """地面や芝生の粒の位置。"""
    indoor: np.ndarray

    def outdoor_share(self) -> float | None:
        """外の地面の割合。粒が少なすぎて分からなければ None。"""
        total = len(self.outdoor) + len(self.indoor)
        if total < MIN_AROUND_SPLATS:
            return None
        return len(self.outdoor) / total


@dataclass(frozen=True)
class Plane:
    normal: np.ndarray
    point: np.ndarray
    residual_m: float
    """粒から面までの距離の中央値。"""


def find_steps(path: Sequence[pycolmap.Rigid3d], points: np.ndarray) -> np.ndarray:
    """歩いた人の足元の位置。

    path は、頭の高さのカメラで歩いた道筋の、撮った順の位置と向き。points は家の中の点。どちらも
    y が下を向く座標で渡す。足元の高さが分からない所は除く。
    """
    heads = [path[0].tgt_origin_in_src()]
    for pose in path[1:]:
        head = pose.tgt_origin_in_src()
        across, up, along = head - heads[-1]
        if np.hypot(across, along) >= STEP_M or abs(up) >= RISE_M:
            heads.append(head)
    steps = []
    for head in heads:
        ground = find_ground(points, head)
        if ground is not None:
            steps.append((head[0], ground, head[2]))
    return turn_over(np.array(steps).reshape(-1, 3))


def find_levels(steps: np.ndarray) -> list[Level]:
    """足元の集まる高さを、低い順に返す。"""
    heights = steps[:, 1]
    ordered = np.sort(heights)
    counts = np.searchsorted(ordered, heights + SAME_HEIGHT_M, "right") - np.searchsorted(
        ordered, heights - SAME_HEIGHT_M, "left"
    )
    levels = []
    while counts.max(initial=0) >= MIN_STEPS:
        middle = heights[counts.argmax()]
        near = np.abs(heights - middle) <= AROUND_LEVEL_M
        height = float(np.median(heights[near]))
        spread = float(np.median(np.abs(heights[near] - height)))
        levels.append(Level(height, spread, steps[near]))
        counts[np.abs(heights - middle) <= APART_M] = 0
    return sorted(levels, key=lambda level: level.height_m)


def look_around(
    level: Level, points: np.ndarray, is_outdoor: np.ndarray, is_indoor: np.ndarray
) -> Surroundings:
    """is_outdoor と is_indoor は、粒ごとの、地面や芝生か、床や敷物か。"""
    [flat] = np.nonzero(
        (is_outdoor | is_indoor) & (np.abs(points[:, 1] - level.height_m) <= APART_M)
    )
    walked = cKDTree(level.steps[:, [0, 2]])
    apart, _ = walked.query(points[flat][:, [0, 2]], distance_upper_bound=SURROUNDINGS_M)
    near = flat[np.isfinite(apart)]
    return Surroundings(points[near[is_outdoor[near]]], points[near[is_indoor[near]]])


def fit_plane(points: np.ndarray) -> Plane:
    """外れた 1 割の粒を除くことを 2 回くり返して、面を合わせる。"""
    kept = points
    for _ in range(3):
        middle = kept.mean(axis=0)
        # 一番広がりの小さい向きが、面に垂直な向き
        _, _, directions = np.linalg.svd(kept - middle, full_matrices=False)
        normal = directions[2]
        if normal[1] < 0:
            normal = -normal
        residuals = np.abs((points - middle) @ normal)
        used = np.abs((kept - middle) @ normal)
        kept = points[residuals <= np.quantile(used, 0.9)]
    return Plane(normal, middle, float(np.median(used)))


def find_level_under(levels: Sequence[Level], bottom_m: float) -> int | None:
    """下端の高さが bottom_m の物が載っている段の、levels の中の順。どの段よりも下なら None。"""
    under = [
        order for order, level in enumerate(levels) if level.height_m <= bottom_m + STANDING_GAP_M
    ]
    if not under:
        return None
    return under[-1]
