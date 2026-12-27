"""会社が描いた部屋を、チャットの根拠にする。"""

import pytest
from sqlalchemy.orm import Session

from app.chat.rooms_in_house import describe_rooms
from app.chat.schemas import HouseObject, RoomBasis
from app.companies.models import Company
from app.properties.models import PropertyScan
from app.rooms.models import Room
from tests.sample_property import property_scan, save_property
from tests.sample_scan import SampleScan, save, save_fact

# 見本の家の窓は x が 1.5、ドアは x が 2.5 の所にある。どちらも z は 0.5
WEST = [[0, 0.6], [2.5, 0.6], [2.5, 3], [0, 3]]
AROUND_DOOR = [[2.5, 0], [4, 0], [4, 3], [2.5, 3]]


@pytest.fixture
def shown(session: Session, sample: SampleScan, owner: Company) -> PropertyScan:
    scan = property_scan(session, sample.scan)
    save_property(session, owner, [scan])
    return scan


def draw(
    session: Session, shown: PropertyScan, name: str, outline: list[list[float]], floor: float = 0
) -> None:
    save(session, Room(property_scan_id=shown.id, name=name, floor_height_m=floor, outline=outline))


def texts_of(session: Session, shown: PropertyScan) -> list[str]:
    return [found.text for found in describe_rooms(session, shown)]


def test_nothing_is_told_before_rooms_are_drawn(session: Session, shown: PropertyScan):
    assert describe_rooms(session, shown) == []


def test_rooms_are_listed_by_floor(session: Session, shown: PropertyScan):
    draw(session, shown, "寝室", AROUND_DOOR, floor=3)
    draw(session, shown, "台所", AROUND_DOOR)
    draw(session, shown, "玄関", WEST)

    rooms = describe_rooms(session, shown)

    assert [room.text for room in rooms] == ["1 階の部屋は、台所、玄関", "2 階の部屋は、寝室"]
    assert rooms[0].basis == RoomBasis(objects=())


def test_window_just_outside_the_line_belongs_to_the_room(
    session: Session, shown: PropertyScan, sample: SampleScan
):
    save_fact(session, sample.window_opening.entity_id, "opening.normal", [0.0, 0.0, -1.0])
    draw(session, shown, "台所", WEST)
    draw(session, shown, "寝室", WEST, floor=3)

    located = describe_rooms(session, shown)[-1]

    assert located.text == "窓 1 は、1 階の台所にある"
    assert located.basis == RoomBasis(
        objects=(HouseObject(object_id=sample.window.id, name="窓 1"),)
    )


def test_door_between_rooms_belongs_to_both(
    session: Session, shown: PropertyScan, sample: SampleScan
):
    save_fact(session, sample.door_opening.entity_id, "opening.normal", [1.0, 0.0, 0.0])
    draw(session, shown, "台所", [[0, 0], [2.5, 0], [2.5, 3], [0, 3]])
    draw(session, shown, "廊下", AROUND_DOOR)

    assert texts_of(session, shown)[-1] == "ドア 1 は、1 階の廊下と台所の間にある"


def test_openings_that_are_not_in_any_room_are_not_told(
    session: Session, shown: PropertyScan, sample: SampleScan
):
    save_fact(session, sample.window_opening.entity_id, "opening.normal", [0.0, 0.0, -1.0])
    save_fact(session, sample.door_opening.entity_id, "opening.normal", [1.0, 0.0, 0.0])
    save_fact(session, sample.door_opening.entity_id, "opening.confirmed", "not_opening")
    draw(session, shown, "廊下", AROUND_DOOR)

    assert texts_of(session, shown) == ["1 階の部屋は、廊下"]
