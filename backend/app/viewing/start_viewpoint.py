"""内見で最初に立つ位置と向き。"""

import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.facts.adoption import adopted_facts
from app.photos.first_photo import first_photo_id_of
from app.photos.models import Photo
from app.photos.viewer_camera import viewer_camera_of
from app.properties.models import PropertyScan
from app.scene.models import Level
from app.viewing.schemas import Viewpoint

# 床から目までの高さ（メートル）
EYE_HEIGHT = 1.5


def find_start_viewpoint(session: Session, shown: PropertyScan) -> Viewpoint:
    """会社が決めた位置。決めていなければ、最初に写真を撮った所。"""
    if shown.walk_area is None:
        return _stand_at_first_photo(session, shown.scan_id)
    start = shown.walk_area["start"]
    return Viewpoint(
        x=start["x"],
        y=start["floor_height_m"] + EYE_HEIGHT,
        z=start["z"],
        yaw=start["yaw"],
        pitch=0,
    )


def _stand_at_first_photo(session: Session, scan_id: int) -> Viewpoint:
    """最初に写真を撮った所に、同じ向きで立つ。写真を撮った所からなら、3DGS が崩れずに見える。

    カメラは下を向いていることがあるので、水平に見る。歩いても目の高さは変わらないので、
    外から始まるスキャンでも、家に入ったときにちょうどよい高さにする。
    """
    photo = session.scalars(select(Photo).where(Photo.id == first_photo_id_of(scan_id))).one()
    camera = viewer_camera_of(photo)
    x, y, z = camera.position
    floors = find_indoor_floor_heights(session, scan_id)
    if floors:
        y = min(floors) + EYE_HEIGHT
    qx, qy, qz, qw = camera.quaternion
    yaw = math.atan2(2 * (qx * qz + qw * qy), 1 - 2 * (qx * qx + qy * qy))
    return Viewpoint(x=x, y=y, z=z, yaw=yaw, pitch=0)


def find_indoor_floor_heights(session: Session, scan_id: int) -> list[float]:
    levels = session.scalars(select(Level.entity_id).where(Level.scan_id == scan_id)).all()
    return [
        facts["level.height_m"].value
        for facts in adopted_facts(session, levels).values()
        if "level.height_m" in facts
        and "level.kind" in facts
        and facts["level.kind"].value == "indoor_floor"
    ]
