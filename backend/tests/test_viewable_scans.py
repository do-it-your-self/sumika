"""公開していない物件の家を、写真や寸法からも見せないこと。"""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.companies.models import Company
from tests.cognito_tokens import login_as
from tests.sample_property import (
    LISTED,
    NOT_LISTED_YET,
    UNPUBLISHED,
    property_scan,
    save_property,
)
from tests.sample_scan import SampleScan
from tests.test_facts import NEW_WIDTH

pytestmark = pytest.mark.usefixtures("cognito_keys")

PERSON = login_as("person-1")
OWNER = login_as("company-1", groups=["company"])
ANOTHER_COMPANY = login_as("company-2", groups=["company"])
# 会社のグループから外された人
FORMER_COMPANY = login_as("company-1")


def statuses(client: TestClient, sample: SampleScan, viewer: dict[str, str]) -> set[int]:
    """家の情報を返す API と、事実を書き込む API の、それぞれの返事。成功は、どれも 200 とする。"""
    scan = f"/api/scans/{sample.scan.key}"
    photo = f"/api/photos/{sample.front_photo.id}"
    window = f"/api/objects/{sample.window.id}"
    facts = f"/api/entities/{sample.window_opening.entity_id}/facts"
    responses = [
        client.get(path, headers=viewer)
        for path in (
            scan,
            f"{scan}/objects",
            f"{scan}/scene-facts",
            photo,
            f"{photo}/image",
            window,
            f"{window}/photos",
            f"{window}/splats",
            facts,
        )
    ]
    responses += [
        client.post(facts, json=NEW_WIDTH, headers=viewer),
        client.post(f"/api/facts/{sample.window_width.id}/adopt", headers=viewer),
    ]
    listed = client.get("/api/scans", headers=viewer).json()
    assert [row["id"] for row in listed] == [sample.scan.id] * responses[0].is_success
    return {200 if response.is_success else response.status_code for response in responses}


@pytest.mark.parametrize("viewer", [PERSON, OWNER, ANOTHER_COMPANY])
def test_everyone_can_see_a_listed_house(
    client: TestClient, listed_sample: SampleScan, viewer: dict[str, str]
):
    assert statuses(client, listed_sample, viewer) == {200}


@pytest.mark.parametrize("hidden", [UNPUBLISHED, NOT_LISTED_YET])
@pytest.mark.parametrize(
    ("viewer", "status"),
    [(PERSON, 404), (FORMER_COMPANY, 404), (ANOTHER_COMPANY, 404), (OWNER, 200)],
)
def test_only_the_owner_can_see_a_hidden_house(
    client: TestClient,
    session: Session,
    sample: SampleScan,
    owner: Company,
    hidden: dict[str, Any],
    viewer: dict[str, str],
    status: int,
):
    save_property(session, owner, [property_scan(session, sample.scan)], **hidden)

    assert statuses(client, sample, viewer) == {status}


def test_house_is_seen_when_any_of_its_properties_is_listed(
    client: TestClient, session: Session, sample: SampleScan, owner: Company
):
    for changes in (UNPUBLISHED, LISTED):
        save_property(session, owner, [property_scan(session, sample.scan)], **changes)

    assert statuses(client, sample, PERSON) == {200}


@pytest.mark.parametrize(("viewer", "status"), [(PERSON, 404), (OWNER, 200)])
def test_only_companies_can_see_a_house_without_an_owner(
    client: TestClient, sample: SampleScan, viewer: dict[str, str], status: int
):
    """会社は、写真を見て、物件に付けるスキャンを選ぶ。"""
    assert statuses(client, sample, viewer) == {status}


@pytest.mark.parametrize(
    ("viewer", "status"), [(PERSON, 404), (ANOTHER_COMPANY, 404), (OWNER, 200)]
)
def test_only_the_owner_can_see_its_house_without_a_property(
    client: TestClient,
    session: Session,
    sample: SampleScan,
    owner: Company,
    viewer: dict[str, str],
    status: int,
):
    sample.scan.company_id = owner.id
    session.commit()

    assert statuses(client, sample, viewer) == {status}


def test_hidden_house_looks_like_one_that_does_not_exist(client: TestClient, sample: SampleScan):
    def details(photo_id: int, key: str) -> list[str]:
        photo = client.get(f"/api/photos/{photo_id}", headers=PERSON)
        scan = client.get(f"/api/scans/{key}", headers=PERSON)
        return [photo.json()["detail"], scan.json()["detail"]]

    hidden = details(sample.front_photo.id, sample.scan.key)
    missing = details(0, "no-such-house")

    assert hidden == [
        missing[0].replace("ID 0 ", f"ID {sample.front_photo.id} "),
        missing[1].replace("no-such-house", sample.scan.key),
    ]
