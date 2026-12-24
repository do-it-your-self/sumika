"""会社が、自分の物件で歩ける範囲と最初に立つ位置を決め、内見がそれに従う。"""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.properties.models import Property
from tests.cognito_tokens import login_as
from tests.sample_property import property_scan, save_property
from tests.sample_scan import SampleScan, save_fact

pytestmark = pytest.mark.usefixtures("cognito_keys")

PERSON = login_as("person-1")
OWNER = login_as("company-1", groups=["company"])
ANOTHER_COMPANY = login_as("company-2", groups=["company"])

SQUARE = [[0, 0], [4, 0], [4, 4], [0, 4]]


@pytest.fixture
def house(session: Session, sample: SampleScan, owner: Company) -> Property:
    save_fact(session, sample.level.entity_id, "level.kind", "indoor_floor")
    return save_property(session, owner, [property_scan(session, sample.scan)])


def walk_area(**changes: Any) -> dict[str, Any]:
    stairs = {
        "lower_floor_height_m": 0,
        "upper_floor_height_m": 3,
        "path": [[3, 3], [3, 6]],
        "width_m": 0.9,
    }
    return {
        "floors": [{"floor_height_m": 0, "outline": SQUARE}],
        "stairs": [stairs],
        "start": {"floor_height_m": 0, "x": 1, "z": 2, "yaw": 0.5},
    } | changes


def path_of(house: Property) -> str:
    return f"/api/companies/me/properties/{house.id}/walk-area"


def test_saved_area_is_drawn_again_and_followed_in_the_viewing(client: TestClient, house: Property):
    before = client.get(path_of(house), headers=OWNER).json()
    saved = client.put(path_of(house), json=walk_area(), headers=OWNER)
    after = client.get(path_of(house), headers=OWNER).json()
    viewing = client.get(f"/api/properties/{house.id}/viewing", headers=PERSON).json()

    assert before == {"property_name": house.name, "floor_heights_m": [0], "walk_area": None}
    assert saved.status_code == 200
    assert after["walk_area"] == walk_area()
    assert viewing["walk_area"] == walk_area()
    assert viewing["start"] == {"x": 1, "y": 1.5, "z": 2, "yaw": 0.5, "pitch": 0}


@pytest.mark.parametrize(("viewer", "status"), [(ANOTHER_COMPANY, 404), (PERSON, 403), (None, 401)])
def test_only_the_owner_can_draw(
    client: TestClient, house: Property, viewer: dict[str, str] | None, status: int
):
    assert client.get(path_of(house), headers=viewer).status_code == status
    assert client.put(path_of(house), json=walk_area(), headers=viewer).status_code == status
    assert client.get(path_of(house), headers=OWNER).json()["walk_area"] is None


@pytest.mark.parametrize(
    "changes",
    [
        {"floors": []},
        {"floors": [{"floor_height_m": 0, "outline": SQUARE[:2]}]},
        # 範囲の外と、範囲の無い階
        {"start": {"floor_height_m": 0, "x": 5, "z": 2, "yaw": 0}},
        {"start": {"floor_height_m": 3, "x": 1, "z": 2, "yaw": 0}},
        {"stairs": [walk_area()["stairs"][0] | {"lower_floor_height_m": 3}]},
        {"stairs": [walk_area()["stairs"][0] | {"path": [[3, 3]]}]},
    ],
)
def test_area_that_cannot_be_walked_is_refused(
    client: TestClient, house: Property, changes: dict[str, Any]
):
    response = client.put(path_of(house), json=walk_area(**changes), headers=OWNER)

    assert response.status_code == 422
    assert client.get(path_of(house), headers=OWNER).json()["walk_area"] is None
