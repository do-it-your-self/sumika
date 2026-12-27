"""会社が描いた部屋の名前と、窓やドアがどの部屋にあるかを、短い文にする。"""

from collections import defaultdict
from collections.abc import Iterator, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.chat.measurements import Measurement
from app.chat.schemas import HouseObject, RoomBasis
from app.objects.models import SceneObject
from app.properties.models import PropertyScan
from app.rooms.models import Room
from app.rooms.room_space import is_in_room
from app.scans.models import Scan
from app.scene.opening_names import name_openings
from app.scene.scene_facts import describe_scene
from app.scene.schemas import OpeningInScene
from app.viewing.start_viewpoint import find_indoor_floor_heights

# 窓やドアは壁にあり、部屋の線の少し外になることがある。
# 両側へこれだけ（メートル）離れた所が、どの部屋かを見る
REACH = 0.5


def describe_rooms(session: Session, shown: PropertyScan) -> list[Measurement]:
    rooms = session.scalars(
        select(Room).where(Room.property_scan_id == shown.id).order_by(Room.id)
    ).all()
    if not rooms:
        return []
    # 部屋を描いたあとで床の値が無くなっても、部屋の床の高さから階を数える
    floors = sorted(
        find_indoor_floor_heights(session, shown.scan_id) or {room.floor_height_m for room in rooms}
    )
    return [
        *_list_rooms(rooms, floors),
        *_locate_openings(session, session.get_one(Scan, shown.scan_id), rooms, floors),
    ]


def _list_rooms(rooms: Sequence[Room], floors: Sequence[float]) -> Iterator[Measurement]:
    names: dict[str, list[str]] = defaultdict(list)
    for room in rooms:
        names[_floor_name(room, floors)].append(room.name)
    for floor, names_on_floor in sorted(names.items()):
        yield Measurement(f"{floor}の部屋は、{'、'.join(names_on_floor)}", RoomBasis(objects=()))


def _locate_openings(
    session: Session, scan: Scan, rooms: Sequence[Room], floors: Sequence[float]
) -> Iterator[Measurement]:
    openings = describe_scene(session, scan).openings
    names = name_openings(openings)
    objects = {
        row.id: row for row in session.scalars(select(SceneObject).where(SceneObject.id.in_(names)))
    }
    for opening in openings:
        if opening.object_id not in names:
            continue
        beside = _find_rooms_beside(opening, objects[opening.object_id], rooms)
        if not beside:
            continue
        shown = HouseObject(object_id=opening.object_id, name=names[opening.object_id])
        place = f"{_floor_name(beside[0], floors)}の{beside[0].name}"
        if len(beside) == 2:
            place += f"と{beside[1].name}の間"
        yield Measurement(f"{shown.name} は、{place}にある", RoomBasis(objects=(shown,)))


def _find_rooms_beside(
    opening: OpeningInScene, scene_object: SceneObject, rooms: Sequence[Room]
) -> list[Room]:
    """窓やドアの、両側にある部屋。外に面していれば 1 つになる。"""
    normal = opening.facts.get("opening.normal")
    if normal is None:
        return []
    corners = zip(scene_object.box_min, scene_object.box_max, strict=True)
    center = [(low + high) / 2 for low, high in corners]
    beside: list[Room] = []
    for side in (REACH, -REACH):
        point = [at + side * toward for at, toward in zip(center, normal.value, strict=True)]
        found = next((room for room in rooms if is_in_room(room, point)), None)
        if found is not None and found not in beside:
            beside.append(found)
    return beside


def _floor_name(room: Room, floors: Sequence[float]) -> str:
    """地図と同じ、下から数えた階の名前。"""
    nearest = min(range(len(floors)), key=lambda i: abs(floors[i] - room.floor_height_m))
    return f"{nearest + 1} 階"
