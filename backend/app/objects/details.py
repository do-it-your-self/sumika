"""物を、採用中の値や写真と合わせて応答の形にまとめる。"""

from sqlalchemy.orm import Session

from app.facts.adoption import adopted_facts
from app.objects.models import ObjectPhoto, SceneObject
from app.objects.schemas import (
    ObjectDetail,
    ObjectSummary,
    ObjectThumbnail,
    OpeningDetail,
    OpeningSummary,
)
from app.photos.viewer_camera import viewer_camera_of


def describe_object(session: Session, scene_object: SceneObject) -> ObjectDetail:
    summary = ObjectSummary.model_validate(scene_object)
    facts = adopted_facts(session, [scene_object.entity_id])
    return ObjectDetail(
        **summary.model_dump(exclude={"opening"}),
        facts=facts[scene_object.entity_id],
        opening=_describe_opening(session, summary.opening),
        thumbnail=_describe_thumbnail(session, scene_object),
    )


def _describe_opening(session: Session, opening: OpeningSummary | None) -> OpeningDetail | None:
    if opening is None:
        return None
    facts = adopted_facts(session, [opening.entity_id])
    return OpeningDetail(**opening.model_dump(), facts=facts[opening.entity_id])


def _describe_thumbnail(session: Session, scene_object: SceneObject) -> ObjectThumbnail | None:
    photo = scene_object.thumbnail_photo
    if photo is None:
        return None
    box_px = None
    object_photo = session.get(ObjectPhoto, (scene_object.id, photo.id))
    if object_photo is not None:
        box_px = object_photo.box_px
    return ObjectThumbnail(photo_id=photo.id, box_px=box_px, viewer_camera=viewer_camera_of(photo))
