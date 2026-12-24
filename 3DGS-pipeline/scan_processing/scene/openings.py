"""窓とドアの寸法を、粒の位置から測る。

座標は、y が上を向く、ブラウザーの座標。
"""

from dataclasses import dataclass

import numpy as np
from scipy.spatial import cKDTree

UP = np.array([0.0, 1.0, 0.0])
EDGE_PERCENTILES = (2, 98)
"""粒の何 % から何 % までを、窓やドアとするか。離れた所に浮いた数粒で、寸法が大きくならない。"""
INNER_PERCENTILES = (5, 95)
MIN_SOFTNESS_M = 0.01
MIN_SIZE_M = 0.25
"""幅か高さがこれより小さい窓やドアは、間違って名前の付いた切れ端とみなす。"""
GROUND_RADIUS_M = 3.0
GROUND_SPLATS = 200
MIN_GROUND_SPLATS = 20


@dataclass(frozen=True)
class OpeningBox:
    """窓やドアを囲む、向きの付いた箱。"""

    axes: np.ndarray
    """行ごとに、幅、上、奥行きの向き。"""
    low: np.ndarray
    """axes のそれぞれに沿った、箱の始まり。"""
    high: np.ndarray
    softness_m: np.ndarray
    """axes のそれぞれに沿った、端の 1 つのぼやけ。端の位置がどれだけ動きうるか。"""

    @property
    def center(self) -> np.ndarray:
        return (self.low + self.high) / 2 @ self.axes

    @property
    def size_m(self) -> np.ndarray:
        """幅、高さ、奥行き。"""
        return self.high - self.low

    @property
    def size_softness_m(self) -> np.ndarray:
        """size_m がどれだけ動きうるか。向かい合う 2 つの端が、どちらも動きうる。

        粒の端を切り落として測るので、寸法は短めに出る。端 1 つ分では、正しい寸法に届かない。
        """
        return 2 * self.softness_m

    def is_scrap(self) -> bool:
        width, height, _ = self.size_m
        return min(width, height) < MIN_SIZE_M


@dataclass(frozen=True)
class GroundBelow:
    """窓やドアの下の、外の地面。"""

    height_m: float
    spread_m: float


def measure_box(points: np.ndarray) -> OpeningBox:
    """窓やドアは鉛直に立っているので、幅の向きは、水平に一番広がっている向きとする。"""
    flat = points[:, [0, 2]]
    # eigh は、広がりの小さい順に返す
    _, directions = np.linalg.eigh(np.cov(flat.T))
    (across_x, along_x), (across_z, along_z) = directions
    axes = np.array([[along_x, 0, along_z], UP, [across_x, 0, across_z]])
    placed = points @ axes.T
    low, high = np.percentile(placed, EDGE_PERCENTILES, axis=0)
    inner_low, inner_high = np.percentile(placed, INNER_PERCENTILES, axis=0)
    softness = ((inner_low - low) + (high - inner_high)) / 2
    return OpeningBox(axes, low, high, np.maximum(softness, MIN_SOFTNESS_M))


def find_ground_below(box: OpeningBox, outdoor: np.ndarray) -> GroundBelow | None:
    """outdoor は、地面や芝生の粒の位置。近くに外の地面が無ければ None。"""
    apart = np.hypot(*(outdoor[:, [0, 2]] - box.center[[0, 2]]).T)
    nearest = np.argsort(apart)[:GROUND_SPLATS]
    heights = outdoor[nearest[apart[nearest] <= GROUND_RADIUS_M], 1]
    if len(heights) < MIN_GROUND_SPLATS:
        return None
    height = float(np.median(heights))
    return GroundBelow(height, float(np.median(np.abs(heights - height))))


@dataclass(frozen=True)
class Neighbour:
    """窓やドアの近くの物。"""

    number: int
    distance_m: float
    """一番近い粒どうしの距離。"""
    apart_m: float
    """一番近い粒どうしの、水平の距離。"""
    drop_m: float
    """物の上端から、窓やドアの下端までの高さ。正なら、物のほうが低い。"""
    is_below: bool
    """窓やドアの真下にあるか。足場になりうる。"""


NEAR_M = 3.0
BESIDE_M = 0.3
"""物の真ん中が、窓やドアの端からこの距離までなら、真下とみなす。"""
BELOW_APART_M = 1.0
SAMPLES = 4000
"""物の粒は、この数まで間引いて距離を測る。"""


def find_neighbours(
    box: OpeningBox, points: np.ndarray, others: dict[int, np.ndarray]
) -> list[Neighbour]:
    """近い順に返す。points は窓やドアの粒、others は、ほかの物の番号ごとの粒の位置。"""
    around, around_flat = cKDTree(points), cKDTree(points[:, [0, 2]])
    along, _, _ = box.axes
    neighbours = []
    for number, other in others.items():
        some = other[:: -(-len(other) // SAMPLES)]
        distance = around.query(some, distance_upper_bound=NEAR_M)[0].min()
        if distance > NEAR_M:
            continue
        apart = around_flat.query(some[:, [0, 2]])[0].min()
        drop = box.low[1] - np.percentile(other[:, 1], EDGE_PERCENTILES[1])
        beside = abs(np.median((some - box.center) @ along))
        neighbours.append(
            Neighbour(
                number=number,
                distance_m=float(distance),
                apart_m=float(apart),
                drop_m=float(drop),
                is_below=bool(
                    drop > 0 and apart <= BELOW_APART_M and beside <= box.size_m[0] / 2 + BESIDE_M
                ),
            )
        )
    return sorted(neighbours, key=lambda neighbour: neighbour.distance_m)
