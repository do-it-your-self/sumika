"""会社が、スキャンから判定した階を直すと、間取り図と部屋が付いてくる。"""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.floor_plans.models import FloorPlan
from app.properties.models import Property
from app.property_documents.models import PropertyDocument, PropertyDocumentFile
from app.rooms.models import Room
from app.scans.models import StorageRoot
from app.scene.models import Level
from tests.cognito_tokens import login_as
from tests.sample_property import NOW, property_scan, save_property
from tests.sample_scan import SampleScan, save, save_entity, save_fact

pytestmark = pytest.mark.usefixtures("cognito_keys")

PERSON = login_as("person-1")
OWNER = login_as("company-1", groups=["company"])
ANOTHER_COMPANY = login_as("company-2", groups=["company"])
OUTLINE = [[0, 1], [2, 1], [2, -3], [0, -3]]


@pytest.fixture
def house(session: Session, sample: SampleScan, owner: Company) -> Property:
    """スキャンから、高さ 0 と 3 の 2 つの階が判定された家。"""
    for height in (3.0, 0.0):
        entity = save_entity(session, sample.scan.id, "level", f"level:floor-{height}")
        save(session, Level(scan_id=sample.scan.id, entity_id=entity.id))
        save_fact(session, entity.id, "level.kind", "indoor_floor")
        save_fact(session, entity.id, "level.height_m", height, unit="m")
    return save_property(session, owner, [property_scan(session, sample.scan)])


def floors_url(house: Property) -> str:
    return f"/api/companies/me/properties/{house.id}/floors"


def edited(height_m: float, previous_height_m: float | None = None) -> dict[str, float | None]:
    return {"height_m": height_m, "previous_height_m": previous_height_m}


def floor(height_m: float, has_floor_plan: bool = False, room_count: int = 0) -> dict[str, Any]:
    return {"height_m": height_m, "has_floor_plan": has_floor_plan, "room_count": room_count}


def draw_room(session: Session, house: Property, name: str, height: float) -> None:
    save(
        session,
        Room(property_scan_id=house.scans[0].id, name=name, floor_height_m=height, outline=OUTLINE),
    )


def place_plan(session: Session, house: Property, height: float) -> None:
    save(session, StorageRoot(name="見本", storage="local", location="見本"))
    document = save(
        session,
        PropertyDocument(property_id=house.id, title="間取り図", created_at=NOW, updated_at=NOW),
    )
    file = save(
        session,
        PropertyDocumentFile(
            document_id=document.id,
            position=0,
            original_name="間取り図.png",
            content_type="image/png",
            bytes=1,
            path="sample.png",
            root="見本",
            uploaded_at=NOW,
        ),
    )
    pins = [
        {"on_image": [0.1, 0.1], "on_floor": [0, 0]},
        {"on_image": [0.9, 0.5], "on_floor": [8, 4]},
    ]
    save(
        session,
        FloorPlan(
            property_scan_id=house.scans[0].id,
            floor_height_m=height,
            file_id=file.id,
            page_number=1,
            pins=pins,
        ),
    )


def map_of(client: TestClient, house: Property) -> Any:
    return client.get(f"/api/properties/{house.id}/map", headers=PERSON).json()


def test_floors_found_in_the_scan_are_used_until_edited(client: TestClient, house: Property):
    assert client.get(floors_url(house), headers=OWNER).json() == [floor(0), floor(3)]


def test_plans_and_rooms_follow_their_floor(client: TestClient, session: Session, house: Property):
    draw_room(session, house, "リビング", 0)
    draw_room(session, house, "寝室", 3)
    # 階の判定が少しずれる前に描いたもの
    draw_room(session, house, "書斎", 3.2)
    place_plan(session, house, 2.9)

    saved = client.put(
        floors_url(house), json=[edited(4.5, 3), edited(0, 0), edited(-3)], headers=OWNER
    )

    assert saved.json() == [floor(-3), floor(0, room_count=1), floor(4.5, True, 2)]
    shown = map_of(client, house)
    assert shown["floor_heights_m"] == [-3, 0, 4.5]
    assert {room["name"]: room["floor_height_m"] for room in shown["rooms"]} == {
        "リビング": 0,
        "寝室": 4.5,
        "書斎": 4.5,
    }
    assert [plan["floor_height_m"] for plan in shown["floor_plans"]] == [4.5]


def test_what_was_on_a_removed_floor_is_gone(client: TestClient, session: Session, house: Property):
    draw_room(session, house, "リビング", 0)
    draw_room(session, house, "寝室", 3)
    place_plan(session, house, 3)

    client.put(floors_url(house), json=[edited(0, 0)], headers=OWNER)

    shown = map_of(client, house)
    assert shown["floor_heights_m"] == [0]
    assert [room["name"] for room in shown["rooms"]] == ["リビング"]
    assert shown["floor_plans"] == []


def test_slightly_different_heights_are_shown_on_the_same_floor(
    client: TestClient, session: Session, house: Property
):
    draw_room(session, house, "寝室", 3.2)
    place_plan(session, house, 2.8)

    company = f"/api/companies/me/properties/{house.id}"
    [room] = client.get(f"{company}/rooms", headers=OWNER).json()["rooms"]
    [plan] = client.get(f"{company}/floor-plans", headers=OWNER).json()["floor_plans"]
    shown = map_of(client, house)

    heights = [row["floor_height_m"] for row in (room, plan, *shown["rooms"])]
    assert [*heights, shown["floor_plans"][0]["floor_height_m"]] == [3] * 4


def test_another_property_with_the_same_scan_is_not_changed(
    client: TestClient, session: Session, house: Property, owner: Company, sample: SampleScan
):
    neighbor = save_property(session, owner, [property_scan(session, sample.scan)])

    client.put(floors_url(house), json=[edited(1, 0)], headers=OWNER)

    assert client.get(floors_url(neighbor), headers=OWNER).json() == [floor(0), floor(3)]


def test_viewing_starts_at_the_eye_height_of_the_lowest_edited_floor(
    client: TestClient, house: Property
):
    client.put(floors_url(house), json=[edited(1, 0), edited(3, 3)], headers=OWNER)

    viewing = client.get(f"/api/properties/{house.id}/viewing", headers=PERSON).json()

    assert viewing["start"]["y"] == 2.5


@pytest.mark.parametrize(
    "floors",
    [
        [],
        [edited(0, 0), edited(0.3)],
        [edited(0, 0), edited(3, 0)],
    ],
)
def test_floors_that_cannot_be_told_apart_are_refused(
    client: TestClient, house: Property, floors: list[dict[str, float | None]]
):
    response = client.put(floors_url(house), json=floors, headers=OWNER)

    assert response.status_code == 422


def test_editing_floors_that_are_already_changed_is_refused(client: TestClient, house: Property):
    client.put(floors_url(house), json=[edited(1, 0)], headers=OWNER)

    response = client.put(floors_url(house), json=[edited(2, 0)], headers=OWNER)

    assert response.status_code == 409
    assert client.get(floors_url(house), headers=OWNER).json() == [floor(1)]


@pytest.mark.parametrize(
    ("viewer", "status"), [(None, 401), (PERSON, 403), (ANOTHER_COMPANY, 404), (OWNER, 200)]
)
def test_only_the_owner_can_edit_floors(
    client: TestClient, house: Property, viewer: dict[str, str] | None, status: int
):
    answers = [
        client.get(floors_url(house), headers=viewer),
        client.put(floors_url(house), json=[edited(0, 0)], headers=viewer),
    ]

    assert [answer.status_code for answer in answers] == [status] * 2
