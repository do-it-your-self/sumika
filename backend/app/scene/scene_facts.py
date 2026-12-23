"""床の段、窓とドア、その関係を、採用中の値と合わせて 1 つの文書にまとめる。"""

from collections import defaultdict
from collections.abc import Iterable, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.facts.adoption import adopted_facts
from app.facts.models import Entity
from app.objects.models import Opening, SceneObject
from app.objects.schemas import LabelDetail
from app.scans.details import describe_scan
from app.scans.models import Scan
from app.scene.models import Level, Relation
from app.scene.schemas import (
    LevelInScene,
    OpeningInScene,
    RelationInScene,
    RelationTarget,
    SceneFacts,
)


def describe_scene(session: Session, scan: Scan) -> SceneFacts:
    return SceneFacts(
        scan=describe_scan(session, scan),
        levels=_describe_levels(session, scan),
        openings=_describe_openings(session, scan),
    )


def _describe_levels(session: Session, scan: Scan) -> list[LevelInScene]:
    levels = session.scalars(
        select(Level)
        .options(joinedload(Level.entity))
        .where(Level.scan_id == scan.id)
        .order_by(Level.id)
    ).all()
    facts = adopted_facts(session, [level.entity_id for level in levels])
    return [
        LevelInScene(
            id=level.id,
            entity_id=level.entity_id,
            ref=level.entity.ref,
            facts=facts[level.entity_id],
        )
        for level in levels
    ]


def _describe_openings(session: Session, scan: Scan) -> list[OpeningInScene]:
    openings = session.scalars(
        select(Opening)
        .options(
            joinedload(Opening.entity), joinedload(Opening.object).joinedload(SceneObject.label)
        )
        .where(Opening.scan_id == scan.id)
        .order_by(Opening.id)
    ).all()
    facts = adopted_facts(session, [opening.entity_id for opening in openings])
    relations = _relations_by_subject(session, openings)
    return [
        OpeningInScene(
            id=opening.id,
            entity_id=opening.entity_id,
            ref=opening.entity.ref,
            kind=opening.kind,
            object_id=opening.object_id,
            label=LabelDetail.model_validate(opening.object.label),
            facts=facts[opening.entity_id],
            relations=relations[opening.entity_id] + relations[opening.object.entity_id],
        )
        for opening in openings
    ]


def _relations_by_subject(
    session: Session, openings: Sequence[Opening]
) -> dict[int, list[RelationInScene]]:
    """窓やドアから見た関係を、主の対象の ID で引けるようにして返す。

    近い物と下にある物は窓やドアに、載っている床の段は物のほうに付いているので、両方を集める。
    """
    subject_ids = [opening.entity_id for opening in openings]
    subject_ids += [opening.object.entity_id for opening in openings]
    rows = session.scalars(
        select(Relation)
        .options(joinedload(Relation.target))
        .where(Relation.subject_entity_id.in_(subject_ids))
        .order_by(Relation.id)
    ).all()
    facts = adopted_facts(session, [row.entity_id for row in rows])
    target_objects = _objects_by_entity(session, [row.target_entity_id for row in rows])

    relations: dict[int, list[RelationInScene]] = defaultdict(list)
    for row in rows:
        relations[row.subject_entity_id].append(
            RelationInScene(
                kind=row.kind,
                target=_describe_target(row.target, target_objects.get(row.target_entity_id)),
                facts=facts[row.entity_id],
            )
        )
    return relations


def _objects_by_entity(session: Session, entity_ids: Iterable[int]) -> dict[int, SceneObject]:
    rows = session.scalars(
        select(SceneObject)
        .options(joinedload(SceneObject.label))
        .where(SceneObject.entity_id.in_(entity_ids))
    )
    return {row.entity_id: row for row in rows}


def _describe_target(entity: Entity, scene_object: SceneObject | None) -> RelationTarget:
    target = RelationTarget(
        entity_id=entity.id, type=entity.type, ref=entity.ref, object_id=None, label=None
    )
    if scene_object is not None:
        target.object_id = scene_object.id
        target.label = LabelDetail.model_validate(scene_object.label)
    return target
