"""テスト用のスキャン。実在しない家に、床の段、窓、ドア、木が 1 つずつある。"""

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.database import Base
from app.facts.models import Entity, Fact
from app.objects.models import Label, LabelSet, ObjectPhoto, Opening, SceneObject, SplatFlagSet
from app.photos.models import Camera, Photo
from app.scans.models import FileRef, Scan, StorageRoot
from app.scene.models import Level, Relation

NOW = datetime(2026, 1, 1, tzinfo=UTC)


@dataclass
class SampleScan:
    scan: Scan
    storage: StorageRoot
    front_photo: Photo
    side_photo: Photo
    window: SceneObject
    door: SceneObject
    tree: SceneObject
    window_opening: Opening
    window_width: Fact
    door_opening: Opening
    level: Level


def save[Row: Base](session: Session, row: Row) -> Row:
    """DB に入れて、番号の付いた行を返す。"""
    session.add(row)
    session.flush()
    return row


def save_entity(session: Session, scan_id: int | None, type: str, ref: str | None = None) -> Entity:
    return save(session, Entity(scan_id=scan_id, type=type, ref=ref, created_at=NOW))


def save_fact(session: Session, entity_id: int, key: str, value: Any, **columns: Any) -> Fact:
    """3DGS から測った、採用中の値。ほかの出どころや状態にするときは columns で渡す。"""
    defaults = {
        "source": "measured_3dgs",
        "method": {"tool": "sample"},
        "status": "adopted",
        "created_at": NOW,
        "created_by": "sample",
    }
    return save(
        session, Fact(subject_entity_id=entity_id, key=key, value=value, **(defaults | columns))
    )


def save_sample_scan(session: Session, key: str, image_dir: Path) -> SampleScan:
    scan_entity = save_entity(session, None, "scan")
    scan = save(
        session,
        Scan(
            entity_id=scan_entity.id,
            key=key,
            name="見本の家",
            frame="viewer",
            units="m",
            # 2 倍にして、y と z を逆にし、x に 1 を足す
            colmap_to_viewer=[[2, 0, 0, 1], [0, -2, 0, 0], [0, 0, -2, 0], [0, 0, 0, 1]],
            created_at=NOW,
        ),
    )
    scan_entity.scan_id = scan.id
    save_fact(session, scan_entity.id, "frame.meters_per_unit", 1.0, unit="m")

    storage = save(session, StorageRoot(name=key, storage="local", location=str(image_dir)))
    front_photo, side_photo = _save_photos(session, scan, storage)
    window, door, tree = _save_objects(session, scan, storage)
    _save_window_photos(session, window, front_photo, side_photo)
    save_fact(session, window.entity_id, "object.thumbnail_photo", side_photo.name)

    window_opening = _save_opening(session, window, "window")
    door_opening = _save_opening(session, door, "door")
    window_width = save_fact(session, window_opening.entity_id, "opening.width_m", 2.0, unit="m")
    save_fact(
        session,
        window_opening.entity_id,
        "opening.width_m",
        3.0,
        unit="m",
        source="ai_estimate",
        status="candidate",
    )

    level_entity = save_entity(session, scan.id, "level", "level:ground")
    level = save(session, Level(scan_id=scan.id, entity_id=level_entity.id))
    save_fact(session, level.entity_id, "level.height_m", 0.0, unit="m")

    near = _save_relation(session, scan, "near", window_opening.entity_id, tree.entity_id)
    save_fact(session, near.entity_id, "relation.distance_m", 4.0, unit="m")
    _save_relation(session, scan, "on_level", window.entity_id, level.entity_id)
    _save_relation(session, scan, "on_level", tree.entity_id, level.entity_id)

    return SampleScan(
        scan=scan,
        storage=storage,
        front_photo=front_photo,
        side_photo=side_photo,
        window=window,
        door=door,
        tree=tree,
        window_opening=window_opening,
        window_width=window_width,
        door_opening=door_opening,
        level=level,
    )


def _save_file(session: Session, scan: Scan, storage: StorageRoot, role: str, path: str) -> FileRef:
    return save(session, FileRef(scan_id=scan.id, role=role, root=storage.name, path=path))


def _save_photos(session: Session, scan: Scan, storage: StorageRoot) -> list[Photo]:
    """正面の写真と、そこから COLMAP の z の向きに 1 進んだ所の写真。"""
    camera = save(
        session,
        Camera(
            scan_id=scan.id,
            colmap_id=1,
            model="PINHOLE",
            width=400,
            height=200,
            fx=100.0,
            fy=100.0,
            cx=200.0,
            cy=100.0,
            params=[100.0, 100.0, 200.0, 100.0],
        ),
    )
    photos = []
    for name, tz in (("front.jpg", 0.0), ("side.jpg", -1.0)):
        (Path(storage.location) / name).write_bytes(name.encode())
        image_file = _save_file(session, scan, storage, "photo", name)
        entity = save_entity(session, scan.id, "photo", f"photo:{name}")
        photo = Photo(
            scan_id=scan.id,
            entity_id=entity.id,
            name=name,
            camera_id=camera.id,
            qw=1.0,
            qx=0.0,
            qy=0.0,
            qz=0.0,
            tx=0.0,
            ty=0.0,
            tz=tz,
            kind="real",
            used_for_training=True,
            image_file_id=image_file.id,
        )
        photos.append(save(session, photo))
    return photos


def _save_objects(session: Session, scan: Scan, storage: StorageRoot) -> list[SceneObject]:
    label_set = save(session, LabelSet(scan_id=scan.id, name="sample", method={}))
    flag_files = [
        _save_file(session, scan, storage, role, role)
        for role in ("splat", "splat_labels", "splat_objects", "splat_labels_meta")
    ]
    # 粒ごとの物の番号。1 粒に 2 バイト
    (Path(storage.location) / "splat_objects").write_bytes(bytes([1, 0, 2, 0, 3, 0]))
    flag_set = save(
        session,
        SplatFlagSet(
            scan_id=scan.id,
            label_set_id=label_set.id,
            splat_file_id=flag_files[0].id,
            labels_file_id=flag_files[1].id,
            objects_file_id=flag_files[2].id,
            meta_file_id=flag_files[3].id,
            splat_count=30,
            method={},
        ),
    )
    objects = []
    for number, (name, ja) in enumerate((("window", "窓"), ("door", "ドア"), ("tree", "木")), 1):
        save(
            session,
            Label(label_set_id=label_set.id, label_id=number, name=name, ja=ja, kind="object"),
        )
        entity = save_entity(session, scan.id, "object", f"object:{number}")
        scene_object = SceneObject(
            scan_id=scan.id,
            entity_id=entity.id,
            flag_set_id=flag_set.id,
            local_id=number,
            label_set_id=label_set.id,
            label_id=number,
            splat_count=10,
            box_min=[number, 0.0, 0.0],
            box_max=[number + 1.0, 1.0, 1.0],
        )
        objects.append(save(session, scene_object))
    return objects


def _save_window_photos(session: Session, window: SceneObject, front: Photo, side: Photo) -> None:
    """窓は、横からの写真に一番よく写っている。"""
    for photo, rank, box_px in ((front, 2, [10, 20, 30, 40]), (side, 1, [50, 60, 70, 80])):
        save(
            session,
            ObjectPhoto(
                object_id=window.id,
                photo_id=photo.id,
                rank=rank,
                visible_splats=10,
                agreeing_splats=9,
                box_px=box_px,
                in_frame=True,
            ),
        )
    window.thumbnail_photo_id = side.id
    session.flush()


def _save_opening(session: Session, scene_object: SceneObject, kind: str) -> Opening:
    entity = save_entity(session, scene_object.scan_id, "opening", f"opening:{kind}")
    return save(
        session,
        Opening(
            scan_id=scene_object.scan_id, entity_id=entity.id, object_id=scene_object.id, kind=kind
        ),
    )


def _save_relation(session: Session, scan: Scan, kind: str, subject: int, target: int) -> Relation:
    entity = save_entity(session, scan.id, "relation")
    return save(
        session,
        Relation(
            scan_id=scan.id,
            entity_id=entity.id,
            kind=kind,
            subject_entity_id=subject,
            target_entity_id=target,
        ),
    )
