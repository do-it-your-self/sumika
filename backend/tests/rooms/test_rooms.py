"""会社が部屋の区画を描き、内見する人が、部屋の名前と、部屋へ移ったときの視点を受け取る。"""

import math
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.floor_outline import is_inside
from app.properties.models import Property
from app.scene.models import Level
from tests.cognito_tokens import login_as
from tests.sample_property import LISTED, UNPUBLISHED, property_scan, save_property
from tests.sample_scan import SampleScan, save, save_entity, save_fact

pytestmark = pytest.mark.usefixtures("cognito_keys")

PERSON = login_as("person-1")
OWNER = login_as("company-1", groups=["company"])
ANOTHER_COMPANY = login_as("company-2", groups=["company"])

# 見本の家の写真は、どちらも高さ 0 で -z を向く。正面は x が 1 で z が 0、横は x が 1 で z が -2
LIVING = {
    "name": "リビング",
    "floor_height_m": -1.5,
    "outline": [[0, 1], [2, 1], [2, -3], [0, -3]],
}
HALLWAY = {"name": "廊下", "floor_height_m": -1.5, "outline": [[2, 1], [3, 1], [3, -3]]}


@pytest.fixture
def house(session: Session, sample: SampleScan, owner: Company) -> Property:
    return save_property(session, owner, [property_scan(session, sample.scan)])


@pytest.fixture
def drawn_rooms(house: Property) -> str:
    return f"/api/companies/me/properties/{house.id}/rooms"


def rooms_drawn(client: TestClient, drawn_rooms: str) -> Any:
    return client.get(drawn_rooms, headers=OWNER).json()["rooms"]


def map_of(client: TestClient, house: Property) -> Any:
    return client.get(f"/api/properties/{house.id}/map", headers=PERSON).json()


def viewpoint_of(client: TestClient, house: Property) -> Any:
    [room] = map_of(client, house)["rooms"]
    return room["viewpoint"]


def test_saved_rooms_replace_the_ones_drawn_before(client: TestClient, drawn_rooms: str):
    client.put(drawn_rooms, json=[LIVING], headers=OWNER)

    saved = client.put(drawn_rooms, json=[HALLWAY, LIVING], headers=OWNER)

    assert saved.status_code == 200
    assert saved.json() == [HALLWAY, LIVING]
    assert rooms_drawn(client, drawn_rooms) == [HALLWAY, LIVING]


def test_saving_no_rooms_erases_them(client: TestClient, drawn_rooms: str):
    client.put(drawn_rooms, json=[LIVING], headers=OWNER)

    client.put(drawn_rooms, json=[], headers=OWNER)

    assert rooms_drawn(client, drawn_rooms) == []


@pytest.mark.parametrize("method", ["GET", "PUT"])
@pytest.mark.parametrize(
    ("viewer", "status"), [(None, 401), (PERSON, 403), (ANOTHER_COMPANY, 404), (OWNER, 200)]
)
def test_only_the_owner_can_draw(
    client: TestClient,
    drawn_rooms: str,
    method: str,
    viewer: dict[str, str] | None,
    status: int,
):
    response = client.request(method, drawn_rooms, json=[LIVING], headers=viewer)

    assert response.status_code == status


@pytest.mark.parametrize(
    "mistake",
    [
        {"name": " "},
        {"outline": [[0, 0], [1, 0]]},
        {"outline": [[0, 0], [1, 0], [1]]},
        {"floor_height_m": None},
    ],
)
def test_a_room_without_a_name_or_a_shape_is_refused(
    client: TestClient, drawn_rooms: str, mistake: dict[str, Any]
):
    client.put(drawn_rooms, json=[HALLWAY], headers=OWNER)

    response = client.put(drawn_rooms, json=[LIVING | mistake], headers=OWNER)

    assert response.status_code == 422
    assert rooms_drawn(client, drawn_rooms) == [HALLWAY]


@pytest.mark.parametrize(
    ("changes", "viewer", "status"),
    [
        (LISTED, PERSON, 200),
        (LISTED, None, 401),
        (UNPUBLISHED, OWNER, 200),
        (UNPUBLISHED, PERSON, 404),
        (UNPUBLISHED, ANOTHER_COMPANY, 404),
    ],
)
def test_the_map_is_shown_to_those_who_can_view_the_house(
    client: TestClient,
    session: Session,
    sample: SampleScan,
    owner: Company,
    changes: dict[str, Any],
    viewer: dict[str, str] | None,
    status: int,
):
    house = save_property(session, owner, [property_scan(session, sample.scan)], **changes)

    response = client.get(f"/api/properties/{house.id}/map", headers=viewer)

    assert response.status_code == status


def test_the_floors_inside_the_house_are_known_before_rooms_are_drawn(
    client: TestClient, session: Session, sample: SampleScan, house: Property, drawn_rooms: str
):
    for number, (kind, height) in enumerate(
        [("indoor_floor", 1.5), ("outdoor_ground", -2), ("indoor_floor", -1.5)]
    ):
        entity = save_entity(session, sample.scan.id, "level", f"level:floor-{number}")
        save(session, Level(scan_id=sample.scan.id, entity_id=entity.id))
        save_fact(session, entity.id, "level.kind", kind)
        save_fact(session, entity.id, "level.height_m", height, unit="m")

    assert client.get(drawn_rooms, headers=OWNER).json() == {"rooms": []}
    empty = {"floor_heights_m": [-1.5, 1.5], "floor_plans": [], "rooms": []}
    assert map_of(client, house) == empty


def test_viewers_enter_a_room_where_a_photo_was_taken_toward_its_middle(
    client: TestClient, house: Property, drawn_rooms: str
):
    client.put(drawn_rooms, json=[LIVING], headers=OWNER)

    [room] = map_of(client, house)["rooms"]

    # 横の写真も部屋の中だが、部屋の真ん中に背を向けている
    assert room == {
        **LIVING,
        "id": room["id"],
        "viewpoint": {"x": 1, "y": 0, "z": 0, "yaw": pytest.approx(0), "pitch": 0},
    }


def test_viewers_face_the_way_the_photo_was_taken(
    client: TestClient, session: Session, sample: SampleScan, house: Property, drawn_rooms: str
):
    # どちらも +z を向いて撮った。真ん中を向くのは、横の写真だけになる
    turn = math.radians(180) / 2
    sample.front_photo.qw, sample.front_photo.qy = math.cos(turn), math.sin(turn)
    sample.side_photo.qw, sample.side_photo.qy = math.cos(turn), math.sin(turn)
    sample.side_photo.tz = 1
    session.commit()
    client.put(drawn_rooms, json=[LIVING], headers=OWNER)

    viewpoint = viewpoint_of(client, house)

    assert (viewpoint["x"], viewpoint["z"]) == (pytest.approx(1), pytest.approx(-2))
    assert abs(viewpoint["yaw"]) == pytest.approx(math.pi)


@pytest.mark.parametrize("floor_height_m", [1.4, -2.9])
def test_photos_taken_on_another_floor_are_not_used(
    client: TestClient, house: Property, drawn_rooms: str, floor_height_m: float
):
    room = LIVING | {"floor_height_m": floor_height_m}
    client.put(drawn_rooms, json=[room], headers=OWNER)

    assert viewpoint_of(client, house) is None


def test_restored_pictures_are_not_used(
    client: TestClient, session: Session, sample: SampleScan, house: Property, drawn_rooms: str
):
    for photo in (sample.front_photo, sample.side_photo):
        photo.kind = "restored"
    session.commit()
    client.put(drawn_rooms, json=[LIVING], headers=OWNER)

    assert viewpoint_of(client, house) is None


def test_the_notch_of_an_l_shaped_room_is_outside():
    outline = [(0, 0), (4, 0), (4, 2), (2, 2), (2, 4), (0, 4)]

    assert is_inside(outline, 1, 3)
    assert is_inside(outline, 3, 1)
    assert not is_inside(outline, 3, 3)
    assert not is_inside(outline, -1, 1)
