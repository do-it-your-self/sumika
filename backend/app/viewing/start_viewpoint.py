"""内見で最初に立つ位置と向き。"""

import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.floors.floor_heights import find_floor_heights
from app.photos.first_photo import first_photo_id_of
from app.photos.models import Photo
from app.photos.viewer_camera import floor_direction_of, viewer_camera_of
from app.properties.models import PropertyScan
from app.uploads.storage import LocalFolder, S3Bucket
from app.viewing.schemas import Viewpoint

# 床から目までの高さ（メートル）
EYE_HEIGHT = 1.5


def find_start_viewpoint(
    session: Session, storage: LocalFolder | S3Bucket, shown: PropertyScan
) -> Viewpoint:
    """最初に写真を撮った所に、同じ向きで立つ。写真を撮った所からなら、3DGS が崩れずに見える。

    カメラは下を向いていることがあるので、水平に見る。歩いても目の高さは変わらないので、
    外から始まるスキャンでも、家に入ったときにちょうどよい高さにする。
    """
    scan_id = shown.scan_id
    photo = session.scalars(select(Photo).where(Photo.id == first_photo_id_of(scan_id))).one()
    camera = viewer_camera_of(photo)
    x, y, z = camera.position
    floors = find_floor_heights(session, storage, shown)
    if floors:
        y = min(floors) + EYE_HEIGHT
    direction_x, direction_z = floor_direction_of(camera)
    return Viewpoint(x=x, y=y, z=z, yaw=math.atan2(-direction_x, -direction_z), pitch=0)
