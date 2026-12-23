"""テストで使う、小さな撮影位置のモデル。"""

from collections.abc import Collection, Mapping, Sequence

import numpy as np
import pycolmap

PINHOLE = pycolmap.Camera(model="PINHOLE", width=100, height=80, params=[90, 90, 50, 40])


def look_from(center: Sequence[float], turn_deg: float = 0) -> pycolmap.Rigid3d:
    """center から、縦の軸のまわりに turn_deg 度だけ回した向きを見る、撮影位置と向き。"""
    rotation = pycolmap.Rotation3d(np.array([0, np.radians(turn_deg), 0]))
    return pycolmap.Rigid3d(rotation, -(rotation.matrix() @ np.array(center, float)))


def make_model(
    poses: Mapping[str, pycolmap.Rigid3d],
    camera: pycolmap.Camera = PINHOLE,
    points_seen: Mapping[str, int] | None = None,
    seen_together: Sequence[Collection[str]] = (),
    first_id: int = 11,
) -> pycolmap.Reconstruction:
    """写真の番号は、poses の順に first_id から。どの写真も、別々の 3D の点が points_seen 個見える。

    seen_together の組ごとに、その組の写真のどれにも写っている点を、1 つずつ足す。
    """
    model = pycolmap.Reconstruction()
    model.add_camera_with_trivial_rig(
        pycolmap.Camera(
            camera_id=1,
            model=camera.model_name,
            width=camera.width,
            height=camera.height,
            params=camera.params,
        )
    )
    tracks = [pycolmap.Track() for _ in seen_together]
    for image_id, (name, pose) in enumerate(poses.items(), start=first_id):
        alone = [pycolmap.Track() for _ in range((points_seen or {}).get(name, 1))]
        shared = [
            track for track, names in zip(tracks, seen_together, strict=True) if name in names
        ]
        image = pycolmap.Image(name=name, camera_id=1, image_id=image_id)
        image.points2D = pycolmap.Point2DList(
            [pycolmap.Point2D(np.array([10.0, 20.0])) for _ in [*alone, *shared]]
        )
        model.add_image_with_trivial_frame(image, pose)
        for index, track in enumerate([*alone, *shared]):
            track.add_element(image_id, index)
        for index, track in enumerate(alone):
            model.add_point3D(np.array([index, 0, 5.0]), track, np.array([9, 8, 7], np.uint8))
    for index, track in enumerate(tracks):
        model.add_point3D(np.array([index, 1, 5.0]), track, np.array([9, 8, 7], np.uint8))
    return model
