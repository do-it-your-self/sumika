"""粒ごとのラベルと、そこから分けた物、物の写る写真を入れる。"""

from pathlib import Path

from sqlalchemy.orm import Session

from app.facts.adoption import adopted_facts
from app.objects.models import Label, LabelSet, ObjectPhoto, SceneObject, SplatFlagSet
from app.photos.models import Photo
from app.scan_loading.artifacts import ManifestFiles, ScenePart, SplatLabels
from app.scan_loading.entities import SceneEntities
from app.scan_loading.files import ScanFiles
from app.scans.models import Scan


def load_objects(
    session: Session,
    scan: Scan,
    entities: SceneEntities,
    files: ScanFiles,
    locations: ManifestFiles,
) -> dict[int, SceneObject]:
    """入れた物を、粒ごとの物のファイルにある番号で引けるようにして返す。"""
    prefix = locations.splat_labels.path
    splat_file = files.add("splat", locations.web_splat.path)
    labels_file = files.add("splat_labels", f"{prefix}.bin")
    objects_file = files.add("splat_objects", f"{prefix}-objects.bin")
    meta_file = files.add("splat_labels_meta", f"{prefix}.json")

    meta = SplatLabels.model_validate_json(files.locate(meta_file.path).read_bytes())
    # ラベルは粒の並び順だけで Splat と結び付くので、違う Splat と組むと、すべてずれる
    if meta.splat.sha256 != splat_file.sha256:
        raise ValueError(f"{meta_file.path} は、{splat_file.path} に付けたラベルではありません")
    # 1 粒の番号は、名前のファイルでは 1 バイト、物のファイルでは 2 バイト
    for file, bytes_per_splat in ((labels_file, 1), (objects_file, 2)):
        if file.bytes != meta.splats * bytes_per_splat:
            raise ValueError(f"{file.path} の大きさが、粒の数（{meta.splats}）と合いません")

    label_set = LabelSet(scan_id=scan.id, name=Path(prefix).name, method=meta.method)
    session.add(label_set)
    session.flush()
    session.add_all(
        Label(label_set_id=label_set.id, label_id=label.id, **label.model_dump(exclude={"id"}))
        for label in meta.labels
    )
    flag_set = SplatFlagSet(
        scan_id=scan.id,
        label_set_id=label_set.id,
        splat_file_id=splat_file.id,
        labels_file_id=labels_file.id,
        objects_file_id=objects_file.id,
        meta_file_id=meta_file.id,
        splat_count=meta.splats,
        splat_sha256=meta.splat.sha256,
        method=meta.method,
    )
    session.add(flag_set)
    object_entities = {
        item.id: entities.add("object", f"object:{item.id}") for item in meta.objects
    }
    session.flush()

    objects = {
        item.id: SceneObject(
            scan_id=scan.id,
            entity_id=object_entities[item.id].id,
            flag_set_id=flag_set.id,
            local_id=item.id,
            label_set_id=label_set.id,
            label_id=item.label,
            splat_count=item.splats,
            box_min=item.box.min,
            box_max=item.box.max,
        )
        for item in meta.objects
    }
    session.add_all(objects.values())
    session.flush()
    return objects


def load_object_photos(
    session: Session,
    objects: dict[int, SceneObject],
    photos: dict[str, Photo],
    parts: list[ScenePart],
) -> None:
    """物の写る写真を入れ、物の代表の写真を決める。

    代表の写真は、採用中の値（object.thumbnail_photo）があればその写真、無ければ順位が 1 番の写真。
    """
    for part in parts:
        for item in part.object_photos:
            scene_object = objects[item.object]
            for seen in item.photos:
                photo = photos[seen.photo]
                session.add(
                    ObjectPhoto(
                        object_id=scene_object.id,
                        photo_id=photo.id,
                        **seen.model_dump(exclude={"photo"}),
                    )
                )
                if seen.rank == 1:
                    scene_object.thumbnail_photo_id = photo.id

    facts = adopted_facts(session, [scene_object.entity_id for scene_object in objects.values()])
    for scene_object in objects.values():
        thumbnail = facts[scene_object.entity_id].get("object.thumbnail_photo")
        if thumbnail is not None:
            scene_object.thumbnail_photo_id = photos[thumbnail.value].id
    session.flush()
