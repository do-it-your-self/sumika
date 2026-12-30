"""内見している人の問い合わせと、担当者の返信。だれが読めて、だれが書けるか。"""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.properties.models import Property
from tests.cognito_tokens import login_as
from tests.sample_property import UNPUBLISHED, property_scan, save_property
from tests.sample_scan import SampleScan

pytestmark = pytest.mark.usefixtures("cognito_keys")

OWNER = login_as("company-1", groups=["company"])
OTHER_COMPANY = login_as("company-2", groups=["company"])
PERSON = login_as("person-1")
OTHER_PERSON = login_as("person-2")


@pytest.fixture
def house(session: Session, sample: SampleScan, owner: Company) -> Property:
    return save_property(session, owner, [property_scan(session, sample.scan)])


def issue(client: TestClient, house: Property) -> dict[str, Any]:
    return client.post(
        f"/api/companies/me/properties/{house.id}/viewing-links", headers=OWNER
    ).json()


def open_link(link: dict[str, Any]) -> dict[str, str]:
    return {"Authorization": f"Bearer viewing-link:{link['token']}:{link['password']}"}


def disable(client: TestClient, link: dict[str, Any]) -> dict[str, Any]:
    response = client.post(f"/api/companies/me/viewing-links/{link['id']}/disable", headers=OWNER)
    return response.json()


def send(client: TestClient, house: Property, viewer: dict[str, str], body: str = "質問です"):
    address = f"/api/properties/{house.id}/inquiry-messages"
    return client.post(address, json={"body": body}, headers=viewer)


def read(client: TestClient, house: Property, viewer: dict[str, str]) -> list[tuple[str, str]]:
    response = client.get(f"/api/properties/{house.id}/inquiry-messages", headers=viewer)
    assert response.status_code == 200
    return [(message["sender"], message["body"]) for message in response.json()]


def rooms(client: TestClient, headers: dict[str, str] = OWNER) -> list[dict[str, Any]]:
    response = client.get("/api/companies/me/inquiry-rooms", headers=headers)
    assert response.status_code == 200
    return response.json()


def reply(client: TestClient, house: Property, headers: dict[str, str] = OWNER, body: str = "はい"):
    address = f"/api/companies/me/properties/{house.id}/inquiry-replies"
    return client.post(address, json={"body": body}, headers=headers)


def texts(room: dict[str, Any]) -> list[str]:
    return [message["body"] for message in room["messages"]]


def test_visitor_and_company_continue_one_inquiry(client: TestClient, house: Property):
    visitor = open_link(issue(client, house))

    assert read(client, house, visitor) == []
    assert send(client, house, visitor, "  駐車場は\nありますか？ ").status_code == 201
    assert reply(client, house, body="1 台分あります").status_code == 201
    send(client, house, visitor, "ありがとうございます")

    messages = [
        ("viewer", "駐車場は\nありますか？"),
        ("company", "1 台分あります"),
        ("viewer", "ありがとうございます"),
    ]
    assert read(client, house, visitor) == messages
    [room] = rooms(client)
    assert [(row["sender"], row["body"]) for row in room["messages"]] == messages
    assert (room["property_id"], room["property_name"]) == (house.id, house.name)


def test_people_who_logged_in_can_inquire_too(client: TestClient, house: Property):
    send(client, house, PERSON)
    reply(client, house)

    assert read(client, house, PERSON) == [("viewer", "質問です"), ("company", "はい")]


def test_inquiries_of_others_cannot_be_read(client: TestClient, house: Property):
    link, other_link = issue(client, house), issue(client, house)
    send(client, house, open_link(link), "URL から")
    send(client, house, PERSON, "ログインした人から")

    assert read(client, house, open_link(link)) == [("viewer", "URL から")]
    assert read(client, house, PERSON) == [("viewer", "ログインした人から")]
    for others in (open_link(other_link), OTHER_PERSON, OTHER_COMPANY):
        assert read(client, house, others) == []


def test_only_the_owner_can_see_received_inquiries_and_reply(client: TestClient, house: Property):
    visitor = open_link(issue(client, house))
    send(client, house, visitor)

    assert rooms(client, OTHER_COMPANY) == []
    assert reply(client, house, OTHER_COMPANY).status_code == 404
    for headers, status in ((PERSON, 403), (visitor, 401)):
        response = client.get("/api/companies/me/inquiry-rooms", headers=headers)
        assert response.status_code == status
        assert reply(client, house, headers).status_code == status

    assert read(client, house, visitor) == [("viewer", "質問です")]


def test_there_is_nothing_to_reply_to_without_an_inquiry(client: TestClient, house: Property):
    assert rooms(client) == []
    assert reply(client, house).status_code == 404


def test_inquiries_are_kept_apart_by_house(
    client: TestClient, session: Session, sample: SampleScan, house: Property, owner: Company
):
    other = save_property(session, owner, [property_scan(session, sample.scan)])
    hidden = save_property(session, owner, [property_scan(session, sample.scan)], **UNPUBLISHED)
    visitor = open_link(issue(client, house))
    send(client, house, PERSON, "1 軒目")
    send(client, other, PERSON, "2 軒目")

    assert read(client, house, PERSON) == [("viewer", "1 軒目")]
    # 最後に文が届いた物件が先
    assert [(room["property_id"], texts(room)) for room in rooms(client)] == [
        (other.id, ["2 軒目"]),
        (house.id, ["1 軒目"]),
    ]
    # URL から開いた人は、掲載中でも、ほかの物件には問い合わせられない
    assert send(client, other, visitor).status_code == 404
    assert send(client, hidden, PERSON).status_code == 404
    assert send(client, hidden, open_link(issue(client, hidden))).status_code == 201


def test_reply_goes_to_the_latest_person_who_is_still_waiting(client: TestClient, house: Property):
    send(client, house, PERSON, "A です")
    send(client, house, OTHER_PERSON, "B です")

    [room] = rooms(client)
    assert (texts(room), room["unanswered_count"]) == (["A です", "B です"], 2)

    reply(client, house, body="B さんへ")
    reply(client, house, body="A さんへ")
    assert read(client, house, OTHER_PERSON)[-1] == ("company", "B さんへ")
    assert read(client, house, PERSON)[-1] == ("company", "A さんへ")
    assert rooms(client)[0]["unanswered_count"] == 0

    # 全員に返信した後は、最後に文を送った人に届ける
    reply(client, house, body="追記です")
    assert read(client, house, OTHER_PERSON)[-1] == ("company", "追記です")


def test_disabled_link_is_read_but_not_replied_to(client: TestClient, house: Property):
    link = issue(client, house)
    send(client, house, open_link(link))
    disable(client, link)

    assert send(client, house, open_link(link)).status_code == 404
    [room] = rooms(client)
    assert (texts(room), room["unanswered_count"], room["can_reply"]) == (["質問です"], 0, False)
    # 相手が読めない返信は、送らせない
    assert reply(client, house).status_code == 409
    assert rooms(client) == [room]


def test_reply_skips_a_disabled_link(client: TestClient, house: Property):
    link = issue(client, house)
    send(client, house, PERSON, "A です")
    send(client, house, open_link(link), "URL からです")
    disable(client, link)

    assert rooms(client)[0]["unanswered_count"] == 1
    assert reply(client, house).status_code == 201
    assert read(client, house, PERSON)[-1] == ("company", "はい")


@pytest.mark.parametrize("body", ["", " \n ", "あ" * 2001, "a\0b"])
def test_unusable_text_is_refused(client: TestClient, house: Property, body: str):
    assert send(client, house, PERSON, body).status_code == 422
    assert rooms(client) == []
