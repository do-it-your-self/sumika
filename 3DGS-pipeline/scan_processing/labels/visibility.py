"""Splat の粒のうち、写真に写っているものを探す。"""

import math

import numpy as np
import pycolmap

NEAREST_M = 0.05
"""カメラにこれより近い粒は、写っていないものとする。"""
CELL_PX = 4
"""一番手前の粒を、何画素四方ごとに探すか。粒の中心どうしにはすき間があるので、1 画素では細かい。"""


def find_seen(
    points: np.ndarray, image: pycolmap.Image, camera: pycolmap.Camera, depth_m: float
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """写っている粒の番号と、写っている画素の行と列。

    points は粒の位置で、撮影位置と同じ座標。一番手前の粒から depth_m までの奥行きにあるものだけを
    選ぶ。それより奥の粒は、手前の物に隠れている。
    """
    pose = image.cam_from_world().matrix().astype(np.float32)
    in_camera = points.astype(np.float32) @ pose[:, :3].T + pose[:, 3]
    [in_front] = np.nonzero(in_camera[:, 2] > NEAREST_M)
    x, y, depth = in_camera[in_front].T
    lens = camera.calibration_matrix()
    columns = np.floor(lens[0, 0] * x / depth + lens[0, 2])
    rows = np.floor(lens[1, 1] * y / depth + lens[1, 2])
    inside = (columns >= 0) & (columns < camera.width) & (rows >= 0) & (rows < camera.height)
    rows, columns = rows[inside].astype(int), columns[inside].astype(int)
    depth, seen = depth[inside], in_front[inside]

    cells_across = math.ceil(camera.width / CELL_PX)
    cells = rows // CELL_PX * cells_across + columns // CELL_PX
    nearest = np.full(math.ceil(camera.height / CELL_PX) * cells_across, np.inf, np.float32)
    np.minimum.at(nearest, cells, depth)
    shown = depth <= nearest[cells] + depth_m
    return seen[shown], rows[shown], columns[shown]
