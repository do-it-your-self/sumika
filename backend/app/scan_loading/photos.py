"""カメラと写真を、COLMAP が求めた姿勢と一緒に入れる。"""

import csv
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.orm import Session

from app.photos.models import Camera, Photo
from app.scan_loading.artifacts import ManifestFiles
from app.scan_loading.colmap import ColmapCamera, read_cameras, read_images
from app.scan_loading.entities import SceneEntities
from app.scan_loading.files import ScanFiles
from app.scans.models import Scan


@dataclass(frozen=True)
class Frame:
    """動画から切り出した 1 枚の、時刻と、ぼやけの点数。"""

    time_s: float
    blur: float


def load_photos(
    session: Session,
    scan: Scan,
    entities: SceneEntities,
    files: ScanFiles,
    locations: ManifestFiles,
) -> dict[str, Photo]:
    """入れた写真を、ファイル名で引けるようにして返す。"""
    cameras_file = files.add("colmap_model", f"{locations.colmap_model.path}/cameras.bin")
    images_file = files.add("colmap_model", f"{locations.colmap_model.path}/images.bin")
    files.add("colmap_model", f"{locations.colmap_model.path}/points3D.bin")
    frames_file = files.add("frames_csv", locations.frames_csv.path)

    cameras = _add_cameras(session, scan, read_cameras(files.locate(cameras_file.path)))
    frames = _read_frames(files.locate(frames_file.path))
    images = read_images(files.locate(images_file.path))

    photo_entities = {image.name: entities.add("photo", f"photo:{image.name}") for image in images}
    image_files = {
        image.name: files.add_without_hash("photo", f"{locations.photos_dir.path}/{image.name}")
        for image in images
    }
    session.flush()

    photos = {}
    for image in images:
        qw, qx, qy, qz = image.rotation
        tx, ty, tz = image.translation
        frame_index = _frame_index(image.name, frames)
        photos[image.name] = Photo(
            scan_id=scan.id,
            entity_id=photo_entities[image.name].id,
            name=image.name,
            camera_id=cameras[image.camera_id].id,
            qw=qw,
            qx=qx,
            qy=qy,
            qz=qz,
            tx=tx,
            ty=ty,
            tz=tz,
            kind="real",
            used_for_training=True,
            frame_index=frame_index,
            time_s=frames[frame_index].time_s,
            blur=frames[frame_index].blur,
            image_file_id=image_files[image.name].id,
        )
    session.add_all(photos.values())
    session.flush()
    return photos


def _add_cameras(
    session: Session, scan: Scan, colmap_cameras: list[ColmapCamera]
) -> dict[int, Camera]:
    cameras = {}
    for camera in colmap_cameras:
        fx, fy, cx, cy = camera.params
        cameras[camera.id] = Camera(
            scan_id=scan.id,
            colmap_id=camera.id,
            model="PINHOLE",
            width=camera.width,
            height=camera.height,
            fx=fx,
            fy=fy,
            cx=cx,
            cy=cy,
            params=camera.params,
        )
    session.add_all(cameras.values())
    session.flush()
    return cameras


def _read_frames(path: Path) -> dict[int, Frame]:
    with path.open(encoding="utf-8", newline="") as lines:
        return {
            int(row["frame"]): Frame(time_s=float(row["time_s"]), blur=float(row["blur"]))
            for row in csv.DictReader(lines)
        }


def _frame_index(photo_name: str, frames: dict[int, Frame]) -> int:
    """写真のファイル名は、動画の中の何枚目かの番号になっている。"""
    index = int(Path(photo_name).stem)
    if index not in frames:
        raise ValueError(f"写真 {photo_name} の時刻が、frames.csv にありません")
    return index
