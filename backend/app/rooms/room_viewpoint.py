"""部屋へ移ったときの視点。"""

import math
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.photos.models import Photo
from app.photos.schemas import ViewerCamera
from app.photos.viewer_camera import floor_direction_of, viewer_camera_of
from app.rooms.floor_outline import is_inside, middle_of
from app.rooms.models import Room
from app.viewing.schemas import Viewpoint
from app.viewing.start_viewpoint import EYE_HEIGHT

# 床からこの高さ（メートル）までで撮った写真を、その階で撮ったものとみなす
MAX_CAMERA_HEIGHT = 2.2


def find_cameras(session: Session, scan_id: int) -> list[ViewerCamera]:
    """写真を撮った姿勢。直した画面は、そこで撮ったものではないので除く。"""
    photos = session.scalars(select(Photo).where(Photo.scan_id == scan_id, Photo.kind == "real"))
    return [viewer_camera_of(photo) for photo in photos]


def choose_viewpoint(room: Room, cameras: Sequence[ViewerCamera]) -> Viewpoint | None:
    """部屋の端から、部屋の真ん中へ向けて撮った写真と、同じ所に同じ向きで立つ。

    写真を撮った所から同じ向きに見れば、3DGS が崩れない。端から見れば、部屋の広い範囲が見える。
    """
    taken_inside = [camera for camera in cameras if _is_taken_in(room, camera)]
    if not taken_inside:
        return None
    middle_x, middle_z = middle_of(room.outline)

    def distance_seen_to_middle(camera: ViewerCamera) -> float:
        x, _, z = camera.position
        direction_x, direction_z = floor_direction_of(camera)
        return (middle_x - x) * direction_x + (middle_z - z) * direction_z

    best = max(taken_inside, key=distance_seen_to_middle)
    x, _, z = best.position
    direction_x, direction_z = floor_direction_of(best)
    return Viewpoint(
        x=x,
        y=room.floor_height_m + EYE_HEIGHT,
        z=z,
        yaw=math.atan2(-direction_x, -direction_z),
        pitch=0,
    )


def _is_taken_in(room: Room, camera: ViewerCamera) -> bool:
    x, y, z = camera.position
    return 0 <= y - room.floor_height_m <= MAX_CAMERA_HEIGHT and is_inside(room.outline, x, z)
