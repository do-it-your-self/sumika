"""内見で最初に立つ位置と向き。"""

import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.photos.first_photo import first_photo_id_of
from app.photos.models import Photo
from app.photos.viewer_camera import viewer_camera_of
from app.viewing.schemas import Viewpoint


def find_start_viewpoint(session: Session, scan_id: int) -> Viewpoint:
    """最初に写真を撮った所に、同じ向きで立つ。

    写真を撮った所からなら、3DGS が崩れずに見える。カメラは下を向いていることがあるので、
    見る高さはそのままで、水平に見る。
    """
    photo = session.scalars(select(Photo).where(Photo.id == first_photo_id_of(scan_id))).one()
    camera = viewer_camera_of(photo)
    x, y, z = camera.position
    qx, qy, qz, qw = camera.quaternion
    yaw = math.atan2(2 * (qx * qz + qw * qy), 1 - 2 * (qx * qx + qy * qy))
    return Viewpoint(x=x, y=y, z=z, yaw=yaw, pitch=0)
