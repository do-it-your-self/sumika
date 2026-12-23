"""床の段、部屋、窓とドア、関係を入れる。"""

from sqlalchemy.orm import Session

from app.objects.models import Opening, SceneObject
from app.scan_loading.artifacts import PartEntity, PartOpening, ScenePart
from app.scan_loading.entities import SceneEntities
from app.scans.models import Scan
from app.scene.models import Level, Relation, Space


def load_scene(
    session: Session,
    scan: Scan,
    entities: SceneEntities,
    objects: dict[int, SceneObject],
    parts: list[ScenePart],
) -> None:
    """関係は、ほかの値のファイルに出てくるものも指すので、最後にまとめて入れる。"""
    object_ids = {scene_object.entity_id: scene_object.id for scene_object in objects.values()}
    for part in parts:
        for item in part.entities:
            # 値を付ける工程ごとに、同じ窓やドアが挙がる
            if item.ref not in entities:
                _add_part_entity(session, scan, entities, object_ids, item)

    for part in parts:
        _add_relations(session, scan, entities, part)


def _add_part_entity(
    session: Session,
    scan: Scan,
    entities: SceneEntities,
    object_ids: dict[int, int],
    item: PartEntity | PartOpening,
) -> None:
    if item.type not in ("level", "space", "opening"):
        raise ValueError(f"{item.ref} は、写真やラベルのファイルにありません")
    entity = entities.add(item.type, item.ref)
    session.flush()
    if item.type == "level":
        session.add(Level(scan_id=scan.id, entity_id=entity.id))
    elif item.type == "space":
        session.add(Space(scan_id=scan.id, entity_id=entity.id))
    else:
        session.add(
            Opening(
                scan_id=scan.id,
                entity_id=entity.id,
                object_id=object_ids[entities[item.object].id],
                kind=item.kind,
            )
        )


def _add_relations(session: Session, scan: Scan, entities: SceneEntities, part: ScenePart) -> None:
    relation_entities = [entities.add("relation", relation.ref) for relation in part.relations]
    session.flush()
    session.add_all(
        Relation(
            scan_id=scan.id,
            entity_id=entity.id,
            kind=relation.kind,
            subject_entity_id=entities[relation.subject].id,
            target_entity_id=entities[relation.target].id,
        )
        for entity, relation in zip(relation_entities, part.relations, strict=True)
    )
    session.flush()
