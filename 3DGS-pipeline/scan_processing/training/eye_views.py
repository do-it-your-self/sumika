"""家の中を歩く人の、目の高さからの視点を決める。

写真は、見せたい物に向けて、手の高さで撮る。内見する人は、それとは違う高さと向きから見るので、
その視点の画面も学習に使えるようにする。
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pycolmap
from PIL import Image

from scan_processing.cameras.photo_set import IMAGES, MODEL
from scan_processing.parallel import map_in_threads
from scan_processing.splats.rendering import render_photos

FORWARD = np.array([0.0, 0.0, 1.0])
DOWN = np.array([0.0, 1.0, 0.0])
"""家の座標の下向き。COLMAP と同じで、y が下を向く。"""
# 立って歩く人の頭から足元までは、このくらい離れている
FEET_DEPTHS_M = np.linspace(1.2, 1.9, 15)
FEET_RADIUS_M = 0.6
MIN_FEET_POINTS = 20
# 足元に点が足りないときは、広く見る
AROUND_DEPTHS_M = (0.8, 2.4)
AROUND_RADIUS_M = 1.2
MIN_AROUND_POINTS = 30
AROUND_QUANTILE = 0.85
USUAL_HEAD_HEIGHT_M = 1.6


@dataclass(frozen=True, kw_only=True)
class EyeViewPlan:
    places: int
    """道筋を何か所に分けるか。"""
    turns_deg: tuple[float, ...]
    """1 か所ごとの、歩いていた向きからの角度。右回りが正。"""
    eye_height_m: float
    width: int
    height: int
    focal_ratio: float
    """焦点距離。画面の幅を 1 とする。"""


def place_eye_views(
    path: Sequence[pycolmap.Rigid3d], points: np.ndarray, plan: EyeViewPlan
) -> pycolmap.Reconstruction:
    """目の高さの視点の一式を、名前だけの写真として作る。

    path は、頭の高さのカメラで歩いた道筋の、撮った順の位置と向き。points は、家の中の点。
    """
    focal = plan.focal_ratio * plan.width
    camera = pycolmap.Camera(
        camera_id=1,
        model="PINHOLE",
        width=plan.width,
        height=plan.height,
        params=[focal, focal, plan.width / 2, plan.height / 2],
    )
    views = pycolmap.Reconstruction()
    views.add_camera_with_trivial_rig(camera)
    sections = np.array_split(np.arange(len(path)), min(plan.places, len(path)))
    for place, section in enumerate(sections):
        walker = path[section[len(section) // 2]]
        head = walker.tgt_origin_in_src()
        eye = np.array([head[0], find_ground(points, head) - plan.eye_height_m, head[2]])
        for number, turn_deg in enumerate(plan.turns_deg):
            rotation = _look_level(walker, turn_deg)
            image = pycolmap.Image(
                name=f"eye_{place:03}_{number}.png",
                camera_id=camera.camera_id,
                image_id=views.num_images() + 1,
            )
            pose = pycolmap.Rigid3d(pycolmap.Rotation3d(rotation), -rotation @ eye)
            views.add_image_with_trivial_frame(image, pose)
    return views


def draw_views(python: str, splat: Path, views: pycolmap.Reconstruction, output: Path) -> None:
    """views の視点から描いた画面を、写真の一式と同じ形で output に書く。"""
    (output / MODEL).mkdir(parents=True)
    views.write(output / MODEL)
    (output / IMAGES).mkdir()
    names = sorted(image.name for image in views.images.values())

    def save(pair: tuple[str, np.ndarray]) -> None:
        name, picture = pair
        Image.fromarray(picture).save(output / IMAGES / name)

    pictures = render_photos(python, splat, views, names)
    for _ in map_in_threads(save, zip(names, pictures, strict=True)):
        pass


def find_ground(points: np.ndarray, head: np.ndarray) -> float:
    """head の足元の高さを、y の値で返す。

    足元のすぐ近くで、点の一番多い高さを選ぶ。離れた所を見ないので、段差のある所でも、となりの
    段と取り違えない。
    """
    apart = np.hypot(points[:, 0] - head[0], points[:, 2] - head[2])
    depth = points[:, 1] - head[1]

    feet = depth[apart < FEET_RADIUS_M]
    counts, edges = np.histogram(feet, FEET_DEPTHS_M)
    if counts.sum() >= MIN_FEET_POINTS:
        most = counts.argmax()
        return head[1] + (edges[most] + edges[most + 1]) / 2
    shallow, deep = AROUND_DEPTHS_M
    around = depth[(apart < AROUND_RADIUS_M) & (depth > shallow) & (depth < deep)]
    if len(around) >= MIN_AROUND_POINTS:
        # 床より下にも、少しだけ間違った点がある
        return head[1] + np.quantile(around, AROUND_QUANTILE)
    return head[1] + USUAL_HEAD_HEIGHT_M


def _look_level(walker: pycolmap.Rigid3d, turn_deg: float) -> np.ndarray:
    """walker の向きから turn_deg だけ右に回り、水平を向いたカメラの向き（家からカメラへ）。"""
    forward = walker.rotation.matrix().T @ FORWARD
    heading = np.arctan2(forward[0], forward[2]) + np.radians(turn_deg)
    ahead = np.array([np.sin(heading), 0, np.cos(heading)])
    return np.stack([np.cross(DOWN, ahead), DOWN, ahead])
