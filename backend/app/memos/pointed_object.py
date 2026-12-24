"""手書きで指した所が、どの物か。"""

from math import dist, prod

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.objects.models import SceneObject

Position = tuple[float, float, float]

# 物を囲む箱は、はっきり物と分かる粒だけで作るので、見えている端より少し小さいことがある（メートル）
MARGIN = 0.1


def find_pointed_object(
    session: Session, scan_id: int, eye: Position, surface: Position
) -> tuple[SceneObject | None, Position]:
    """指した物と、札を立てる点。surface は、eye から見て、書いた線の先に見えている表面。"""
    query = select(SceneObject).where(SceneObject.scan_id == scan_id)
    objects = session.scalars(query.options(joinedload(SceneObject.opening))).all()
    return (
        _find_window_seen_through(objects, eye, surface)
        or _find_around(objects, surface)
        or (None, surface)
    )


def _find_window_seen_through(
    objects: list[SceneObject], eye: Position, surface: Position
) -> tuple[SceneObject, Position] | None:
    """ガラスは写らず、窓に書いても、表面は外の景色になる。視線が通り抜けた、一番手前の窓に直す。"""
    crossed = []
    for scene_object in objects:
        if scene_object.opening is None or scene_object.opening.kind != "window":
            continue
        middle = _middle_of_crossing(scene_object, eye, surface)
        if middle is not None:
            crossed.append((scene_object, middle))
    return min(crossed, key=lambda found: dist(eye, found[1]), default=None)


def _middle_of_crossing(
    scene_object: SceneObject, eye: Position, surface: Position
) -> Position | None:
    """eye から surface までの間で、箱を通り抜けていれば、箱の中を通った分の真ん中。"""
    enter, leave = 0.0, 1.0
    for low, high, start, end in zip(
        scene_object.box_min, scene_object.box_max, eye, surface, strict=True
    ):
        if start == end:
            if not low <= start <= high:
                return None
            continue
        near, far = sorted(((low - start) / (end - start), (high - start) / (end - start)))
        enter, leave = max(enter, near), min(leave, far)
    if enter >= leave or leave == 1.0:
        return None
    middle = (enter + leave) / 2
    x, y, z = (start + (end - start) * middle for start, end in zip(eye, surface, strict=True))
    return x, y, z


def _find_around(
    objects: list[SceneObject], surface: Position
) -> tuple[SceneObject, Position] | None:
    """箱に入る物のうち、一番小さい物。棚の上の瓶なら、瓶を指している。無ければ、すぐ近くの物。"""
    near = [row for row in objects if _distance_to(row, surface) <= MARGIN]
    if not near:
        return None
    nearest = min(near, key=lambda row: (_distance_to(row, surface), _volume(row)))
    return nearest, surface


def _distance_to(scene_object: SceneObject, point: Position) -> float:
    """箱の中なら 0。"""
    sides = zip(scene_object.box_min, point, scene_object.box_max, strict=True)
    return dist(point, [min(max(value, low), high) for low, value, high in sides])


def _volume(scene_object: SceneObject) -> float:
    sides = zip(scene_object.box_min, scene_object.box_max, strict=True)
    return prod(high - low for low, high in sides)
