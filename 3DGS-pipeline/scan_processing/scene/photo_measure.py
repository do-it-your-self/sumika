"""写真に写った窓やドアの寸法を、それが付いている壁の面に当てて測る。

写真の画素からは、カメラから見た向きだけが分かる。窓やドアは壁の面にあるとみなせるので、面が
決まれば、画素ごとの位置が決まる。座標は、y が上を向く、ブラウザーの座標。
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import pycolmap
from scipy.ndimage import binary_dilation
from scipy.spatial import cKDTree

from scan_processing.images.close_up import Cut
from scan_processing.labels.visibility import find_seen
from scan_processing.scene.openings import UP
from scan_processing.splats.web import turn_over

# 縁の画素は、切り抜きが少しはみ出すことがある
EDGE_PERCENTILES = (0.5, 99.5)
BORDER_PX = 3
"""写真の端からこの画素数までに届く切り抜きは、写真からはみ出しているとみなす。"""
FRAME_SHARE = 0.06
"""窓やドアのまわりの、壁を探す帯の広さ。短いほうの辺に対する割合。"""
MIN_FRAME_PX = 6
WALL_RADIUS_M = 3.0
"""窓やドアの粒からこれより遠い粒は、窓やドアの付いた壁とはみなさない。"""
DEPTH_M = 0.05
"""一番手前の粒からこの奥行きまでの粒を、写っているとみなす。"""
WALL_THICKNESS_M = 0.03
CELL_M = 0.05
MIN_CELLS = 20
"""面に乗る粒が、CELL_M 四方の升目をこれだけ覆わなければ、壁が見つからなかったことにする。"""
TRIES = 1500
MAX_WALL_SPLATS = 2000
MAX_SLANT_DEG = 70
"""壁をこれより斜めから撮った写真では、わずかな画素の違いで寸法が大きく変わる。"""


@dataclass(frozen=True)
class Wall:
    """鉛直な壁の面。"""

    point: np.ndarray
    normal: np.ndarray
    """面に垂直な、水平の向き。"""

    @property
    def along(self) -> np.ndarray:
        """面に沿った、水平の向き。"""
        return np.cross(UP, self.normal)


@dataclass(frozen=True)
class Extent:
    """写真 1 枚から測った、窓やドアの範囲。"""

    width_m: float
    bottom_m: float
    top_m: float

    @property
    def height_m(self) -> float:
        return self.top_m - self.bottom_m


class View:
    """写真 1 枚の、カメラの位置と、画素ごとの向き。"""

    def __init__(self, image: pycolmap.Image, camera: pycolmap.Camera):
        self._image = image
        self._camera = camera
        self.center = turn_over(image.projection_center())

    def look_along(self, pixels: np.ndarray) -> np.ndarray:
        """pixels は、行ごとの x と y。画素の真ん中へ向かう向きを返す。"""
        lens = self._camera.calibration_matrix()
        flat = np.column_stack([pixels + 0.5, np.ones(len(pixels))])
        in_camera = flat @ np.linalg.inv(lens).T
        rays = turn_over(in_camera @ self._image.cam_from_world().rotation.matrix())
        return rays / np.linalg.norm(rays, axis=1, keepdims=True)

    def find_around(self, mask: np.ndarray, points: np.ndarray) -> np.ndarray:
        """points のうち、mask のまわりの帯に写っている粒の番号。"""
        seen, rows, columns = find_seen(turn_over(points), self._image, self._camera, DEPTH_M)
        return seen[_find_frame(mask)[rows, columns]]


def look_through(cut: Cut, camera: pycolmap.Camera) -> pycolmap.Camera:
    """切り取った画像を撮ったことになるカメラ。"""
    lens = camera.calibration_matrix()
    return pycolmap.Camera(
        model="PINHOLE",
        width=cut.width,
        height=cut.height,
        params=[
            lens[0, 0] / cut.scale_x,
            lens[1, 1] / cut.scale_y,
            (lens[0, 2] - cut.left) / cut.scale_x,
            (lens[1, 2] - cut.top) / cut.scale_y,
        ],
    )


def find_near(points: np.ndarray, opening: np.ndarray) -> np.ndarray:
    """points のうち、窓やドアの付いた壁でありうるもの。opening は、窓やドアの粒の位置。"""
    distances, _ = cKDTree(opening).query(points, distance_upper_bound=WALL_RADIUS_M)
    return points[distances < np.inf]


def _find_frame(mask: np.ndarray) -> np.ndarray:
    rows, columns = np.nonzero(mask)
    shorter = min(np.ptp(rows), np.ptp(columns)) + 1
    width = max(MIN_FRAME_PX, round(FRAME_SHARE * shorter))
    return binary_dilation(mask, iterations=width) & ~mask


def find_wall(points: np.ndarray, toward: np.ndarray) -> Wall | None:
    """points に一番広く重なる、鉛直な面。toward は、カメラから窓やドアへの向き。

    手前の家具や奥の部屋の粒も混ざっているので、2 粒を通る面をいくつも試す。粒の数で比べると、
    粒の詰まった小さな物に負けるので、覆う広さで比べる。
    """
    if len(points) < 2:
        return None
    chance = np.random.default_rng(0)
    some = chance.permutation(points)[:MAX_WALL_SPLATS]
    best, most = None, MIN_CELLS - 1
    for first, second in chance.integers(len(some), size=(TRIES, 2)):
        step = (some[second] - some[first]) * (1, 0, 1)
        if np.linalg.norm(step) < CELL_M:
            continue
        wall = Wall(some[first], np.cross(step / np.linalg.norm(step), UP))
        if _slant(wall, toward) > MAX_SLANT_DEG:
            continue
        on_wall = _find_on(wall, some)
        cells = _count_cells(wall, some[on_wall])
        if cells > most:
            best, most = some[on_wall], cells
    if best is None:
        return None
    middle = best.mean(axis=0)
    _, directions = np.linalg.eigh(np.cov(best[:, [0, 2]].T))
    across_x, across_z = directions[:, 0]
    return Wall(middle, np.array([across_x, 0, across_z]))


def _slant(wall: Wall, toward: np.ndarray) -> float:
    """壁を正面から見ていれば 0 度。"""
    facing = abs(wall.normal @ toward) / np.linalg.norm(toward)
    return float(np.degrees(np.arccos(min(facing, 1))))


def _find_on(wall: Wall, points: np.ndarray) -> np.ndarray:
    return abs((points - wall.point) @ wall.normal) <= WALL_THICKNESS_M


def _count_cells(wall: Wall, points: np.ndarray) -> int:
    placed = np.column_stack([points @ wall.along, points[:, 1]])
    cells = np.floor((placed - placed.min(axis=0)) / CELL_M).astype(int)
    return len(np.unique(cells[:, 0] * (cells[:, 1].max() + 1) + cells[:, 1]))


def reaches_border(mask: np.ndarray) -> bool:
    inside = mask[BORDER_PX:-BORDER_PX, BORDER_PX:-BORDER_PX]
    return np.count_nonzero(inside) < np.count_nonzero(mask)


def measure_mask(view: View, mask: np.ndarray, wall: Wall) -> Extent | None:
    """mask の画素を壁に当てて測る。壁を斜めから見すぎていれば None。"""
    rows, columns = np.nonzero(mask)
    return _measure(view, np.column_stack([columns, rows]), wall, EDGE_PERCENTILES)


def measure_box(view: View, box: Sequence[float], wall: Wall) -> Extent | None:
    """box（左、上、右、下）の 4 辺の真ん中を、壁に当てて測る。

    斜めから見た窓は台形に写り、枠の角は窓の外に出るが、辺の真ん中は窓の縁の近くにある。
    """
    left, top, right, bottom = box
    across, down = (left + right) / 2, (top + bottom) / 2
    middles = np.array([[left, down], [right, down], [across, top], [across, bottom]], float)
    return _measure(view, middles, wall, (0, 100))


def _measure(
    view: View, pixels: np.ndarray, wall: Wall, percentiles: tuple[float, float]
) -> Extent | None:
    rays = view.look_along(pixels)
    if _slant(wall, rays.mean(axis=0)) > MAX_SLANT_DEG:
        return None
    speeds = rays @ wall.normal
    reach = ((wall.point - view.center) @ wall.normal) / speeds
    if (reach <= 0).any():
        return None
    hits = view.center + rays * reach[:, None]
    left, right = np.percentile(hits @ wall.along, percentiles)
    bottom, top = np.percentile(hits[:, 1], percentiles)
    return Extent(float(right - left), float(bottom), float(top))


def stand_on(view: View, extent: Extent, floor_m: float) -> Extent:
    """下端が床に着くように、壁をカメラに近づけるか遠ざけた、同じ画素の範囲。"""
    head_m = view.center[1]
    scale = (head_m - floor_m) / (head_m - extent.bottom_m)
    return Extent(extent.width_m * scale, floor_m, head_m + (extent.top_m - head_m) * scale)
