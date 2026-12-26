"""会社が、自分の物件の公開と非公開を切り替える。"""

from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.properties.models import Property
from tests.cognito_tokens import login_as
from tests.sample_property import LISTED, NOT_LISTED_YET, UNPUBLISHED, property_scan, save_property
from tests.sample_scan import SampleScan

pytestmark = pytest.mark.usefixtures("cognito_keys")

COMPANY = login_as("company-1", groups=["company"])
ANOTHER_COMPANY = login_as("company-2", groups=["company"])
PERSON = login_as("person-1")


def save_sample(session: Session, sample: SampleScan, owner: Company, **changes: Any) -> Property:
    return save_property(session, owner, [property_scan(session, sample.scan)], **changes)


def switch(client: TestClient, property_id: int, published: bool, headers: dict[str, str]):
    return client.put(
        f"/api/companies/me/properties/{property_id}/publication",
        json={"published": published},
        headers=headers,
    )


def listed_ids(client: TestClient) -> list[int]:
    """一般ユーザーの物件一覧に出る物件"""
    return [row["id"] for row in client.get("/api/properties", headers=PERSON).json()]


def test_switching_shows_and_hides_the_property(
    client: TestClient, session: Session, sample: SampleScan, owner: Company
):
    chosen = save_sample(session, sample, owner, **UNPUBLISHED)
    viewing = f"/api/properties/{chosen.id}/viewing"
    assert listed_ids(client) == []

    published = switch(client, chosen.id, True, COMPANY)

    assert published.status_code == 200
    assert published.json()["published"] is True
    # 前に掲載していた日時は変えず、一覧の並びを保つ
    assert datetime.fromisoformat(published.json()["listed_at"]) == UNPUBLISHED["listed_at"]
    assert listed_ids(client) == [chosen.id]
    assert client.get(viewing, headers=PERSON).status_code == 200

    hidden = switch(client, chosen.id, False, COMPANY)

    assert hidden.json()["published"] is False
    assert listed_ids(client) == []
    assert client.get(viewing, headers=PERSON).status_code == 404
    assert client.get("/api/companies/me/properties", headers=COMPANY).json() == [hidden.json()]


def test_publishing_does_not_wait_for_the_listing_date(
    client: TestClient, session: Session, sample: SampleScan, owner: Company
):
    chosen = save_sample(session, sample, owner, **(NOT_LISTED_YET | {"published": False}))

    response = switch(client, chosen.id, True, COMPANY)

    assert datetime.fromisoformat(response.json()["listed_at"]) <= datetime.now(UTC)
    assert listed_ids(client) == [chosen.id]


@pytest.mark.parametrize("state", [LISTED, NOT_LISTED_YET])
def test_publishing_twice_changes_nothing(
    client: TestClient,
    session: Session,
    sample: SampleScan,
    owner: Company,
    state: dict[str, Any],
):
    chosen = save_sample(session, sample, owner, **state)

    response = switch(client, chosen.id, True, COMPANY)

    assert datetime.fromisoformat(response.json()["listed_at"]) == state["listed_at"]


def test_only_the_owner_can_switch(
    client: TestClient, session: Session, sample: SampleScan, owner: Company
):
    chosen = save_sample(session, sample, owner)

    assert switch(client, chosen.id, False, {}).status_code == 401
    assert switch(client, chosen.id, False, PERSON).status_code == 403
    assert switch(client, chosen.id, False, ANOTHER_COMPANY).status_code == 404
    assert listed_ids(client) == [chosen.id]
