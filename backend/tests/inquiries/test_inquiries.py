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


def received(client: TestClient, house: Property) -> list[dict[str, Any]]:
    response = client.get(f"/api/companies/me/properties/{house.id}/inquiries", headers=OWNER)
    assert response.status_code == 200
    return response.json()


def reply(
    client: TestClient, inquiry: dict[str, Any], headers: dict[str, str] = OWNER, body: str = "はい"
):
    address = f"/api/companies/me/inquiries/{inquiry['id']}/replies"
    return client.post(address, json={"body": body}, headers=headers)


def test_visitor_and_company_continue_one_inquiry(client: TestClient, house: Property):
    link = issue(client, house)
    visitor = open_link(link)

    assert read(client, house, visitor) == []
    assert send(client, house, visitor, "  駐車場は\nありますか？ ").status_code == 201
    [inquiry] = received(client, house)
    assert reply(client, inquiry, body="1 台分あります").status_code == 201
    send(client, house, visitor, "ありがとうございます")

    messages = [
        ("viewer", "駐車場は\nありますか？"),
        ("company", "1 台分あります"),
        ("viewer", "ありがとうございます"),
    ]
    assert read(client, house, visitor) == messages
    [inquiry] = received(client, house)
    assert [(row["sender"], row["body"]) for row in inquiry["messages"]] == messages
    assert inquiry["viewing_link"] == link


def test_people_who_logged_in_can_inquire_too(client: TestClient, house: Property):
    send(client, house, PERSON)
    [inquiry] = received(client, house)
    reply(client, inquiry)

    assert inquiry["viewing_link"] is None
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
    [inquiry] = received(client, house)
    address = f"/api/companies/me/properties/{house.id}/inquiries"

    for headers, status in ((OTHER_COMPANY, 404), (PERSON, 403), (visitor, 401)):
        assert client.get(address, headers=headers).status_code == status
        assert reply(client, inquiry, headers).status_code == status

    assert read(client, house, visitor) == [("viewer", "質問です")]


def test_inquiries_are_kept_apart_by_house(
    client: TestClient, session: Session, sample: SampleScan, house: Property, owner: Company
):
    other = save_property(session, owner, [property_scan(session, sample.scan)])
    hidden = save_property(session, owner, [property_scan(session, sample.scan)], **UNPUBLISHED)
    visitor = open_link(issue(client, house))
    send(client, house, PERSON, "1 軒目")
    send(client, other, PERSON, "2 軒目")

    assert read(client, house, PERSON) == [("viewer", "1 軒目")]
    [of_other] = received(client, other)
    assert [message["body"] for message in of_other["messages"]] == ["2 軒目"]
    # URL から開いた人は、掲載中でも、ほかの物件には問い合わせられない
    assert send(client, other, visitor).status_code == 404
    assert send(client, hidden, PERSON).status_code == 404
    assert send(client, hidden, open_link(issue(client, hidden))).status_code == 201


def test_company_can_still_read_inquiries_of_a_disabled_link(client: TestClient, house: Property):
    link = issue(client, house)
    send(client, house, open_link(link))
    disabled = disable(client, link)

    assert send(client, house, open_link(link)).status_code == 404
    [inquiry] = received(client, house)
    assert inquiry["viewing_link"] == disabled
    assert [message["body"] for message in inquiry["messages"]] == ["質問です"]
    # 相手が読めない返信は、送らせない
    assert reply(client, inquiry).status_code == 409
    assert received(client, house) == [inquiry]


def test_the_latest_inquiry_comes_first(client: TestClient, house: Property):
    send(client, house, PERSON)
    send(client, house, OTHER_PERSON)
    second, first = received(client, house)
    # 返信しても、順番は変わらない
    reply(client, first)
    assert [row["id"] for row in received(client, house)] == [second["id"], first["id"]]

    send(client, house, PERSON, "続きです")
    assert [row["id"] for row in received(client, house)] == [first["id"], second["id"]]


@pytest.mark.parametrize("body", ["", " \n ", "あ" * 2001, "a\0b"])
def test_unusable_text_is_refused(client: TestClient, house: Property, body: str):
    assert send(client, house, PERSON, body).status_code == 422
    assert received(client, house) == []
