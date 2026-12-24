"""公開していない物件の家を、写真とチャットからも見せないこと。"""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.chat.router import get_ai_client
from app.companies.models import Company
from app.main import app
from tests.cognito_tokens import login_as
from tests.fake_ai import FakeAi, text_block
from tests.sample_property import (
    LISTED,
    NOT_LISTED_YET,
    UNPUBLISHED,
    property_scan,
    save_property,
)
from tests.sample_scan import SampleScan

pytestmark = pytest.mark.usefixtures("cognito_keys")

PERSON = login_as("person-1")
OWNER = login_as("company-1", groups=["company"])
ANOTHER_COMPANY = login_as("company-2", groups=["company"])
# 会社のグループから外された人
FORMER_COMPANY = login_as("company-1")


def statuses(client: TestClient, sample: SampleScan, viewer: dict[str, str]) -> set[int]:
    """写真の情報、写真の画像、チャットの、それぞれの返事。"""
    ai = FakeAi()
    ai.will_answer(text_block("はい"))
    app.dependency_overrides[get_ai_client] = ai.client
    photo = f"/api/photos/{sample.front_photo.id}"
    chat = f"/api/scans/{sample.scan.key}/chat"
    return {
        client.get(photo, headers=viewer).status_code,
        client.get(f"{photo}/image", headers=viewer).status_code,
        client.post(chat, json={"question": "窓の幅は？"}, headers=viewer).status_code,
    }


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
def test_only_companies_can_see_a_house_without_a_property(
    client: TestClient, sample: SampleScan, viewer: dict[str, str], status: int
):
    """会社は、写真を見て、物件に付けるスキャンを選ぶ。"""
    assert statuses(client, sample, viewer) == {status}


def test_hidden_house_looks_like_one_that_does_not_exist(client: TestClient, sample: SampleScan):
    def details(photo_id: int, key: str) -> list[str]:
        photo = client.get(f"/api/photos/{photo_id}", headers=PERSON)
        chat = client.post(
            f"/api/scans/{key}/chat", json={"question": "窓の幅は？"}, headers=PERSON
        )
        return [photo.json()["detail"], chat.json()["detail"]]

    hidden = details(sample.front_photo.id, sample.scan.key)
    missing = details(0, "no-such-house")

    assert hidden == [
        missing[0].replace("ID 0 ", f"ID {sample.front_photo.id} "),
        missing[1].replace("no-such-house", sample.scan.key),
    ]
