"""会社がカテゴリーを作って物件に付け、見る人がそれを読む。"""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.properties.models import Property
from tests.cognito_tokens import login_as
from tests.sample_property import property_scan, save_property
from tests.sample_scan import SampleScan

pytestmark = pytest.mark.usefixtures("cognito_keys", "owner")

CATEGORIES = "/api/companies/me/categories"
COMPANY = login_as("company-1", groups=["company"])
ANOTHER_COMPANY = login_as("company-2", groups=["company"])
PERSON = login_as("person-1")


@pytest.fixture
def house(session: Session, sample: SampleScan, owner: Company) -> Property:
    return save_property(session, owner, [property_scan(session, sample.scan)])


def create(client: TestClient, name: str, headers: dict[str, str] = COMPANY):
    return client.post(CATEGORIES, json={"name": name}, headers=headers)


def attach(client: TestClient, property_id: int, category_ids: list[int]):
    information = {
        "name": "見本レジデンス 101",
        "address": "見本県見本市 1-2-3",
        "deal_type": "rent",
        "price_yen": 98000,
        "layout": "2LDK",
        "floor_area_m2": 64.8,
        "overview": {},
        "category_ids": category_ids,
    }
    return client.put(
        f"/api/companies/me/properties/{property_id}", json=information, headers=COMPANY
    )


def shown_categories(client: TestClient) -> list[dict[str, Any]]:
    """掲載中の一覧と、会社の一覧に出るカテゴリー。どちらも同じになる"""
    [listed] = client.get("/api/properties", headers=PERSON).json()
    [managed] = client.get("/api/companies/me/properties", headers=COMPANY).json()
    assert listed["categories"] == managed["categories"]
    return listed["categories"]


def test_company_sees_only_its_own_categories_in_created_order(client: TestClient):
    for name in ("駅の近く", "いちおし"):
        assert create(client, name).status_code == 201
    # 名前の重なりは、会社ごとに見る
    assert create(client, "いちおし", ANOTHER_COMPANY).status_code == 201

    listed = client.get(CATEGORIES, headers=COMPANY).json()

    assert [category["name"] for category in listed] == ["駅の近く", "いちおし"]


def test_same_name_is_refused(client: TestClient):
    create(client, "いちおし")

    # 前後の空白は、名前に入れない
    response = create(client, "　いちおし ")

    assert response.status_code == 409
    assert response.json() == {"detail": "「いちおし」は、もうあります"}
    assert len(client.get(CATEGORIES, headers=COMPANY).json()) == 1


@pytest.mark.parametrize("name", ["", " 　"])
def test_blank_name_is_refused(client: TestClient, name: str):
    assert create(client, name).status_code == 422


def test_only_companies_can_use_categories(client: TestClient):
    assert create(client, "いちおし", PERSON).status_code == 403
    assert client.get(CATEGORIES, headers=PERSON).status_code == 403


def test_attached_categories_are_shown_in_created_order(client: TestClient, house: Property):
    first, second, third = (create(client, name).json() for name in ("い", "ろ", "は"))
    assert shown_categories(client) == []

    response = attach(client, house.id, [third["id"], first["id"], third["id"]])

    assert response.json()["categories"] == [first, third]
    assert shown_categories(client) == [first, third]

    attach(client, house.id, [second["id"], third["id"]])

    assert shown_categories(client) == [second, third]


def test_categories_of_other_companies_cannot_be_attached(client: TestClient, house: Property):
    own = create(client, "いちおし").json()
    others = create(client, "よその言葉", ANOTHER_COMPANY).json()
    attach(client, house.id, [own["id"]])

    response = attach(client, house.id, [own["id"], others["id"]])

    assert response.status_code == 404
    assert shown_categories(client) == [own]
