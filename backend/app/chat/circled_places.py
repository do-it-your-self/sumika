"""利用者が画面で囲んだ所にある物の、呼び名を決める。"""

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.chat.measurements import Measurement
from app.chat.schemas import Circle, CircledPlace, HouseObject
from app.objects.models import SceneObject


def name_circled_places(
    session: Session, scan_id: int, measurements: list[Measurement], circles: list[Circle]
) -> list[CircledPlace]:
    """窓とドアは、測った値と同じ、番号の付いた名前で呼ぶ。ほかの物は、種類の名前で呼ぶ。"""
    object_ids = {circle.object_id for circle in circles if circle.object_id is not None}
    objects = session.scalars(
        select(SceneObject)
        .options(joinedload(SceneObject.label))
        .where(SceneObject.scan_id == scan_id, SceneObject.id.in_(object_ids))
    )
    names = {found.id: found.label.ja for found in objects}
    if names.keys() != object_ids:
        raise HTTPException(404, "囲んだ物が、この家にありません")
    for measurement in measurements:
        for shown in measurement.basis.objects:
            if shown.object_id in names:
                names[shown.object_id] = shown.name

    places = []
    for circle in circles:
        place = CircledPlace(line=circle.line, object=None)
        if circle.object_id is not None:
            place.object = HouseObject(object_id=circle.object_id, name=names[circle.object_id])
        places.append(place)
    return places
