"""内見用の URL の発行と無効、URL から開いた人が使えるもの。"""

import re
from base64 import b64encode
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.ai_client import get_ai_client
from app.companies.models import Company
from app.main import app
from app.properties.models import Property
from tests.cognito_tokens import login_as
from tests.facts.test_fact_writers import write
from tests.fake_ai import FakeAi, text_block
from tests.sample_property import LISTED, UNPUBLISHED, property_scan, save_property
from tests.sample_scan import SampleScan, save_sample_scan

pytestmark = pytest.mark.usefixtures("cognito_keys", "uploads")

OWNER = login_as("company-1", groups=["company"])
OTHER_COMPANY = login_as("company-2", groups=["company"])
PERSON = login_as("person-1")
MEMO = {
    "strokes": [[[0.0, 0.0], [0.1, 0.1]]],
    "text": "網戸を確かめる",
    "anchor": [1.5, 0.5, 1.0],
    "splats": [[2, 0.6]],
    "viewpoint": {"x": 1.0, "y": 1.5, "z": 3.0, "yaw": 0.5, "pitch": -0.1},
    "thumbnail": b64encode(b"\xff\xd8\xff...").decode(),
}


@pytest.fixture
def house(session: Session, sample: SampleScan, owner: Company) -> Property:
    """公開していない物件。"""
    return save_property(session, owner, [property_scan(session, sample.scan)], **UNPUBLISHED)


@pytest.fixture
def ai(client: TestClient) -> FakeAi:
    fake = FakeAi()
    app.dependency_overrides[get_ai_client] = fake.client
    fake.will_answer(text_block("はい。"))
    return fake


def issue(client: TestClient, house: Property) -> dict[str, Any]:
    response = client.post(f"/api/companies/me/properties/{house.id}/viewing-links", headers=OWNER)
    assert response.status_code == 201
    return response.json()


def open_link(link: dict[str, Any], **changes: str) -> dict[str, str]:
    """URL から開いて、パスワードを入れた人のリクエストに付くヘッダー。"""
    opened = {**link, **changes}
    return {"Authorization": f"Bearer viewing-link:{opened['token']}:{opened['password']}"}


def disable(client: TestClient, link: dict[str, Any], headers: dict[str, str] = OWNER):
    return client.post(f"/api/companies/me/viewing-links/{link['id']}/disable", headers=headers)


def ask(client: TestClient, house: Property, visitor: dict[str, str], question: str) -> None:
    response = client.post(
        f"/api/properties/{house.id}/chat", json={"question": question}, headers=visitor
    )
    assert response.status_code == 200
    assert "answer_end" in response.text


def test_company_can_see_every_issued_link_with_its_password(client: TestClient, house: Property):
    first, second = issue(client, house), issue(client, house)

    listed = client.get(f"/api/companies/me/properties/{house.id}/viewing-links", headers=OWNER)

    assert listed.json() == [second, first]
    assert first["token"] != second["token"]
    assert len(first["token"]) >= 43
    assert re.fullmatch(r"[0-9]{4}", first["password"])
    assert first["disabled_at"] is None


def test_only_the_owner_can_issue_see_and_disable_links(client: TestClient, house: Property):
    link = issue(client, house)
    address = f"/api/companies/me/properties/{house.id}/viewing-links"

    for headers, status in ((OTHER_COMPANY, 404), (PERSON, 403), (open_link(link), 401)):
        assert client.get(address, headers=headers).status_code == status
        assert client.post(address, headers=headers).status_code == status
        assert disable(client, link, headers).status_code == status

    assert client.get("/api/opened-viewing-link", headers=open_link(link)).status_code == 200


def test_unpublished_house_can_be_viewed_with_the_link(
    client: TestClient, house: Property, sample: SampleScan
):
    visitor = open_link(issue(client, house))

    opened = client.get("/api/opened-viewing-link", headers=visitor).json()
    viewing = client.get(f"/api/properties/{house.id}/viewing", headers=visitor)
    objects = client.get(f"/api/scans/{sample.scan.key}/objects", headers=visitor)

    assert opened == {"property_id": house.id}
    assert viewing.json()["property_name"] == house.name
    assert (
        client.get(f"/api/properties/{house.id}/splat-location", headers=visitor).status_code == 200
    )
    assert client.get(f"/api/properties/{house.id}/map", headers=visitor).status_code == 200
    assert objects.json() != []
    # URL を発行しても、ログインした人には見えないまま
    assert client.get(f"/api/properties/{house.id}/viewing", headers=PERSON).status_code == 404


def test_unusable_links_all_get_the_same_answer(client: TestClient, house: Property):
    link, disabled = issue(client, house), issue(client, house)
    assert disable(client, disabled).json()["disabled_at"] is not None
    wrong_password = f"{(int(link['password']) + 1) % 10_000:04}"

    answers = [
        client.get(path, headers=headers)
        for path in ("/api/opened-viewing-link", f"/api/properties/{house.id}/viewing")
        for headers in (
            open_link(link, password=wrong_password),
            open_link(link, password=""),
            open_link(link, token="unknown"),
            open_link(disabled),
        )
    ]

    assert {answer.status_code for answer in answers} == {404}
    assert len({answer.text for answer in answers}) == 1


def test_links_are_disabled_one_by_one(client: TestClient, house: Property):
    link, other = issue(client, house), issue(client, house)
    first = disable(client, link).json()

    assert disable(client, link).json() == first
    assert client.get("/api/opened-viewing-link", headers=open_link(link)).status_code == 404
    assert client.get("/api/opened-viewing-link", headers=open_link(other)).status_code == 200


def test_other_houses_cannot_be_viewed_with_the_link(
    client: TestClient, session: Session, house: Property, owner: Company, image_dir: Path
):
    other_scan = save_sample_scan(session, "other-house", image_dir)
    # 掲載中でも、URL から開いた人には見せない
    other = save_property(session, owner, [property_scan(session, other_scan.scan)], **LISTED)
    visitor = open_link(issue(client, house))

    for path in (
        f"/api/properties/{other.id}/viewing",
        f"/api/properties/{other.id}/splat-location",
        f"/api/properties/{other.id}/map",
        f"/api/properties/{other.id}/memos",
        f"/api/scans/{other_scan.scan.key}",
        f"/api/photos/{other_scan.front_photo.id}/image",
    ):
        assert client.get(path, headers=visitor).status_code == 404, path
        assert client.get(path, headers=PERSON).status_code == 200, path


def test_visitors_can_only_use_what_the_viewing_needs(client: TestClient, house: Property):
    """API を足したときに、URL から開いた人にも使わせるかを決め忘れると落ちる。"""
    visitor = open_link(issue(client, house))
    open_to_visitors = {
        operation["operationId"]
        for path, methods in app.openapi()["paths"].items()
        for method, operation in methods.items()
        # 物件や物の ID は、無いものにする
        if client.request(method, re.sub(r"{\w+}", "0", path), headers=visitor).status_code != 401
    }

    assert open_to_visitors == {
        "getHealth",
        "getOpenedViewingLink",
        "getViewing",
        "getPropertySplat",
        "getPropertySplatLocation",
        "getHouseMap",
        "getFloorPlanImage",
        "askAboutHouse",
        "editHouseImage",
        "listConversations",
        "getConversation",
        "listMemos",
        "createMemo",
        "updateMemoNote",
        "listOwnMemos",
        "getMemoThumbnail",
        "getMemoPicture",
        "getMemoImage",
        "deleteMemo",
        "listOwnInquiryMessages",
        "sendInquiryMessage",
        "getScan",
        "listScanObjects",
        "findPointedObject",
        "getObject",
        "listObjectSplats",
        "getObjectSplatNumbersLocation",
        "listObjectPhotos",
        "getPhoto",
        "getPhotoImage",
        "getSceneFacts",
        "listEntityFacts",
        # 持ち主の会社だけが書き込める。無い ID では 404 が先に返るので、次のテストで確かめる
        "addEntityFact",
        "adoptFact",
    }


def test_visitors_cannot_write_measurements(
    client: TestClient, house: Property, sample: SampleScan
):
    visitor = open_link(issue(client, house))

    assert write(client, sample, visitor) == [401, 401]


def test_memos_are_shared_by_the_people_who_open_the_same_link(client: TestClient, house: Property):
    link, other_link = issue(client, house), issue(client, house)
    memos = f"/api/properties/{house.id}/memos"

    memo = client.post(memos, json=MEMO, headers=open_link(link)).json()
    client.post(memos, json=MEMO, headers=OWNER)

    assert client.get(memos, headers=open_link(link)).json() == [memo]
    assert client.get(memos, headers=open_link(other_link)).json() == []
    [of_owner] = client.get(memos, headers=OWNER).json()
    assert of_owner["id"] != memo["id"]
    address = f"/api/memos/{memo['id']}"
    for others in (open_link(other_link), OWNER):
        assert client.delete(address, headers=others).status_code == 404
    assert client.delete(address, headers=open_link(link)).status_code == 204


def test_visitors_can_circle_an_object_and_leave_a_memo_on_it(
    client: TestClient, house: Property, sample: SampleScan
):
    visitor = open_link(issue(client, house))
    place = {"seen_from": [3.5, 0.5, 5.0], "surface": [3.5, 0.5, 1.0], "splats": [[1, 0.6]]}

    circled = client.post(
        f"/api/scans/{sample.scan.key}/pointed-object", json=place, headers=visitor
    ).json()
    memo = client.post(
        f"/api/properties/{house.id}/memos",
        json={**MEMO, "object_id": circled["id"]},
        headers=visitor,
    ).json()

    assert circled["id"] == sample.door.id
    assert memo["object"]["id"] == sample.door.id


def test_people_who_open_the_same_link_continue_one_conversation(
    client: TestClient, ai: FakeAi, house: Property
):
    link, other_link = issue(client, house), issue(client, house)
    # 2 人とも、会話の ID を知らないまま質問する
    ask(client, house, open_link(link), "窓の幅は？")
    ask(client, house, open_link(link), "ドアの幅は？")
    ask(client, house, open_link(other_link), "天井の高さは？")
    ask(client, house, OWNER, "会社の質問")

    [listed] = client.get("/api/conversations", headers=open_link(link)).json()
    address = f"/api/conversations/{listed['id']}"
    messages = client.get(address, headers=open_link(link)).json()["messages"]

    questions = [message["body"] for message in messages if message["role"] == "user"]
    assert questions == ["窓の幅は？", "ドアの幅は？"]
    for others in (open_link(other_link), OWNER, PERSON):
        assert client.get(address, headers=others).status_code == 404
    [of_owner] = client.get("/api/conversations", headers=OWNER).json()
    assert of_owner["first_question"] == "会社の質問"
