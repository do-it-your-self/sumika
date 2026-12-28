"""ペンで指した所が、どの物か。囲みの札と、メモの両方で使う。"""

from math import dist

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.objects.models import SceneObject
from app.objects.splats import find_object_covering
from app.uploads.storage import LocalFolder, S3Bucket

Position = tuple[float, float, float]


def find_pointed_object(
    session: Session,
    storage: LocalFolder | S3Bucket,
    scan_id: int,
    eye: Position,
    surface: Position,
    splats: list[tuple[int, float]],
) -> tuple[SceneObject | None, Position]:
    """指した物と、札を立てる点。

    surface は、eye から出した光線の先に見えている表面。
    splats は、そこまでに光線を遮った粒の番号と、遮った量。
    """
    query = select(SceneObject).where(SceneObject.scan_id == scan_id)
    objects = session.scalars(query.options(joinedload(SceneObject.opening))).all()
    window = _find_window_seen_through(objects, eye, surface)
    if window is not None:
        return window
    return find_object_covering(session, storage, scan_id, splats), surface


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
