"""会社が物件の情報を直し、見る人が、詳細画面でそれを読む。"""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.properties.models import Property
from tests.cognito_tokens import login_as
from tests.sample_property import LISTED, UNPUBLISHED, property_scan, save_property
from tests.sample_scan import SampleScan

pytestmark = pytest.mark.usefixtures("cognito_keys")

COMPANY = login_as("company-1", groups=["company"])
ANOTHER_COMPANY = login_as("company-2", groups=["company"])
PERSON = login_as("person-1")

BASICS = {
    "name": "直した名前",
    "address": "見本県見本市 4-5-6",
    "deal_type": "rent",
    "price_yen": 85000,
    "layout": "1LDK",
    "floor_area_m2": 40.5,
}
OVERVIEW = {
    "stations": [
        {"line": "見本線", "name": "見本", "walk_minutes": 4},
        {"line": None, "name": "見本中央", "walk_minutes": None},
    ],
    "management_fee_yen": 8000,
    "deposit": {"unit": "months", "amount": 0},
    "key_money": {"unit": "months", "amount": 1.5},
    "guarantee_deposit": {"unit": "yen", "amount": 50000},
    "renewal_fee": None,
    "fire_insurance": "2 年 21,500 円",
    "guarantor_company": "必要（初回 30%）",
    "other_costs": None,
    "building_type": "mansion",
    "structure": "rc",
    "building_floors": 10,
    "floor": 3,
    "built_month": "2018-10",
    "direction": "south",
    "total_units": 40,
    "parking": None,
    "move_in": "scheduled",
    "move_in_on": "2027-03-01",
    "transaction_role": "broker",
    "contract_type": "ordinary_lease",
    "contract_period": "2 年",
    "conditions": ["pets_negotiable", "two_people"],
    "equipment": ["auto_lock", "elevator"],
}


@pytest.fixture
def house(session: Session, sample: SampleScan, owner: Company) -> Property:
    return save_property(session, owner, [property_scan(session, sample.scan)], **LISTED)


def save(
    client: TestClient,
    property_id: int,
    overview: dict[str, Any],
    headers: dict[str, str] | None = COMPANY,
    **changes: Any,
):
    return client.put(
        f"/api/companies/me/properties/{property_id}",
        json=BASICS | {"category_ids": []} | changes | {"overview": overview},
        headers=headers,
    )


def read_listed(client: TestClient, headers: dict[str, str] = PERSON) -> list[dict[str, Any]]:
    return client.get("/api/properties", headers=headers).json()


def test_saved_information_is_shown_to_people(client: TestClient, house: Property):
    [before] = read_listed(client)

    response = save(client, house.id, OVERVIEW)

    assert response.status_code == 200
    # 公開、掲載を始める日時、スキャン、画像は変わらない
    saved = response.json()
    assert saved == before | BASICS | {"overview": OVERVIEW, "updated_at": saved["updated_at"]}
    # 日時を記録し始める前の物件は、直しても、登録した日時が空のまま
    assert saved["created_at"] is None
    assert saved["updated_at"] is not None
    assert read_listed(client) == [response.json()]


def test_property_without_overview_is_read_as_empty(client: TestClient, house: Property):
    [shown] = read_listed(client)

    overview = shown["overview"]
    assert [value for value in overview.values() if value not in (None, [])] == []
    # 読んだものを、そのまま送り返しても保存できる
    assert save(client, house.id, overview).json()["overview"] == overview


def test_saving_replaces_the_whole_overview(client: TestClient, house: Property):
    save(client, house.id, OVERVIEW)

    overview = save(client, house.id, {"floor": 2}).json()["overview"]

    assert overview["floor"] == 2
    assert overview["stations"] == []
    assert overview["deposit"] is None


def test_blank_texts_are_empty_and_repeated_choices_are_dropped(
    client: TestClient, house: Property
):
    entered = {"parking": "　 ", "other_costs": " 鍵交換 ", "equipment": ["wifi", "wifi"]}

    overview = save(client, house.id, entered).json()["overview"]

    assert overview["parking"] is None
    assert overview["other_costs"] == "鍵交換"
    assert overview["equipment"] == ["wifi"]


@pytest.mark.parametrize(
    "overview",
    [
        {"stations": [{"line": "見本線", "name": " "}]},
        {"stations": [{"name": "見本", "walk_minutes": 0}]},
        {"stations": [{"name": "見本"}] * 11},
        {"management_fee_yen": -1},
        {"deposit": {"unit": "months", "amount": -1}},
        {"deposit": {"unit": "yen", "amount": 0.5}},
        {"structure": "paper"},
        {"built_month": "2018-13"},
        {"floor": 0},
        {"floor": 4, "building_floors": 3},
        {"move_in": "scheduled"},
        {"move_in": "immediate", "move_in_on": "2027-03-01"},
        {"conditions": ["anything"]},
        {"equipment": ["anything"]},
    ],
)
def test_wrong_values_are_refused(client: TestClient, house: Property, overview: dict[str, Any]):
    before = read_listed(client)

    assert save(client, house.id, overview).status_code == 422
    assert read_listed(client) == before


@pytest.mark.parametrize("changes", [{"name": " "}, {"floor_area_m2": 0}, {"price_yen": -1}])
def test_basics_are_checked_like_registration(
    client: TestClient, house: Property, changes: dict[str, Any]
):
    assert save(client, house.id, {}, **changes).status_code == 422


@pytest.mark.parametrize(
    ("headers", "status"), [(None, 401), (PERSON, 403), (ANOTHER_COMPANY, 404)]
)
def test_only_the_owner_can_save(
    client: TestClient, house: Property, headers: dict[str, str] | None, status: int
):
    before = read_listed(client)

    assert save(client, house.id, OVERVIEW, headers).status_code == status
    assert read_listed(client) == before


def test_unpublished_information_is_read_only_by_its_owner(
    client: TestClient, session: Session, sample: SampleScan, owner: Company
):
    hidden = save_property(session, owner, [property_scan(session, sample.scan)], **UNPUBLISHED)
    save(client, hidden.id, OVERVIEW)
    own_list = "/api/companies/me/properties"

    assert read_listed(client) == []
    assert read_listed(client, ANOTHER_COMPANY) == []
    assert client.get(own_list, headers=ANOTHER_COMPANY).json() == []
    assert client.get(own_list, headers=COMPANY).json()[0]["overview"] == OVERVIEW
