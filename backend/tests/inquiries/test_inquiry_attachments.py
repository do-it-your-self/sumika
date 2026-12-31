"""問い合わせと返信に添えたファイルと、引用したメモ。だれが添えられて、だれが読めるか。"""

from base64 import b64encode
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.properties.models import Property
from tests.cognito_tokens import login_as
from tests.sample_property import property_scan, save_property
from tests.sample_scan import SampleScan

pytestmark = pytest.mark.usefixtures("cognito_keys", "uploads")

OWNER = login_as("company-1", groups=["company"])
OTHER_COMPANY = login_as("company-2", groups=["company"])
PERSON = login_as("person-1")
OTHER_PERSON = login_as("person-2")
PDF = b"%PDF-1.7\n..."
PNG = b"\x89PNG\r\n\x1a\n..."
JPEG = b"\xff\xd8\xff..."
MEMO = {
    "strokes": [[[-0.1, 0.0], [0.1, 0.05]]],
    "text": "網戸が破れている",
    "anchor": [1.5, 0.5, 1.0],
    "viewpoint": {"x": 1.0, "y": 1.5, "z": 3.0, "yaw": 0.5, "pitch": -0.1},
    "splats": [[0, 0.6]],
    "thumbnail": b64encode(JPEG).decode(),
}


@pytest.fixture
def house(session: Session, sample: SampleScan, owner: Company) -> Property:
    return save_property(session, owner, [property_scan(session, sample.scan)])


def send(
    client: TestClient,
    house: Property,
    viewer: dict[str, str],
    body: str = "",
    files: list[tuple[str, bytes]] = (),
    memo_ids: list[int] = (),
):
    return client.post(
        f"/api/properties/{house.id}/inquiry-messages",
        data={"body": body, "memo_ids": [str(memo_id) for memo_id in memo_ids]},
        files=[("files", file) for file in files],
        headers=viewer,
    )


def reply(client: TestClient, house: Property, body: str = "", files=()):
    return client.post(
        f"/api/companies/me/properties/{house.id}/inquiry-replies",
        data={"body": body},
        files=[("files", file) for file in files],
        headers=OWNER,
    )


def read(client: TestClient, house: Property, viewer: dict[str, str]) -> list[dict[str, Any]]:
    response = client.get(f"/api/properties/{house.id}/inquiry-messages", headers=viewer)
    assert response.status_code == 200
    return response.json()


def received(client: TestClient, headers: dict[str, str] = OWNER) -> list[dict[str, Any]]:
    rooms = client.get("/api/companies/me/inquiry-rooms", headers=headers).json()
    return [message for room in rooms for message in room["messages"]]


def write_memo(client: TestClient, house: Property, writer: dict[str, str]) -> int:
    response = client.post(f"/api/properties/{house.id}/memos", json=MEMO, headers=writer)
    assert response.status_code == 201
    return response.json()["id"]


def names(message: dict[str, Any]) -> list[tuple[str, str]]:
    return [(file["original_name"], file["content_type"]) for file in message["files"]]


def saved_files(folder: Path) -> list[bytes]:
    return sorted(path.read_bytes() for path in folder.rglob("*") if path.is_file())


def test_files_sent_with_an_inquiry_are_read_by_both(client: TestClient, house: Property):
    response = send(client, house, PERSON, "間取りです", [("間取り.png", PNG), ("図面.pdf", PDF)])

    assert response.status_code == 201
    expected = [("間取り.png", "image/png"), ("図面.pdf", "application/pdf")]
    assert names(response.json()) == expected
    [own] = read(client, house, PERSON)
    [arrived] = received(client)
    assert names(own) == names(arrived) == expected
    png_id = own["files"][0]["id"]
    for address, headers in (
        (f"/api/properties/{house.id}/inquiry-files/{png_id}", PERSON),
        (f"/api/companies/me/inquiry-files/{png_id}", OWNER),
    ):
        file = client.get(address, headers=headers)
        assert (file.content, file.headers["content-type"]) == (PNG, "image/png")
        assert file.headers["cache-control"] == "no-store"


def test_line_breaks_sent_by_a_form_are_kept_as_one(client: TestClient, house: Property):
    response = send(client, house, PERSON, "駐車場は\r\nありますか？", [("間取り.png", PNG)])

    assert response.json()["body"] == "駐車場は\nありますか？"


def test_files_cannot_be_read_by_others(client: TestClient, house: Property):
    [file] = send(client, house, PERSON, files=[("間取り.png", PNG)]).json()["files"]

    own_address = f"/api/properties/{house.id}/inquiry-files/{file['id']}"
    assert client.get(own_address, headers=OTHER_PERSON).status_code == 404
    company_address = f"/api/companies/me/inquiry-files/{file['id']}"
    assert client.get(company_address, headers=OTHER_COMPANY).status_code == 404


def test_company_can_reply_with_only_a_file(client: TestClient, house: Property):
    send(client, house, PERSON, "見積もりをください")

    assert reply(client, house, files=[("見積書.pdf", PDF)]).status_code == 201
    answer = read(client, house, PERSON)[-1]
    assert (answer["sender"], answer["body"], names(answer)) == (
        "company",
        "",
        [("見積書.pdf", "application/pdf")],
    )
    address = f"/api/properties/{house.id}/inquiry-files/{answer['files'][0]['id']}"
    assert client.get(address, headers=PERSON).content == PDF


def test_quoted_memo_is_shown_to_the_company(client: TestClient, house: Property):
    memo_id = write_memo(client, house, PERSON)

    response = send(client, house, PERSON, "ここです", memo_ids=[memo_id])

    assert response.status_code == 201
    [quoted] = response.json()["memos"]
    assert (quoted["id"], quoted["text"], quoted["object"]["label"]["ja"]) == (
        memo_id,
        MEMO["text"],
        "窓",
    )
    assert received(client)[0]["memos"] == [quoted]
    thumbnail = client.get(f"/api/companies/me/quoted-memos/{memo_id}/thumbnail", headers=OWNER)
    assert (thumbnail.content, thumbnail.headers["content-type"]) == (JPEG, "image/jpeg")
    address = f"/api/companies/me/quoted-memos/{memo_id}/thumbnail"
    assert client.get(address, headers=OTHER_COMPANY).status_code == 404


def test_memos_that_were_not_quoted_stay_hidden(client: TestClient, house: Property):
    memo_id = write_memo(client, house, PERSON)
    send(client, house, PERSON, "質問です")

    address = f"/api/companies/me/quoted-memos/{memo_id}/thumbnail"
    assert client.get(address, headers=OWNER).status_code == 404


def test_only_own_memos_of_the_house_can_be_quoted(
    client: TestClient, session: Session, sample: SampleScan, house: Property, owner: Company
):
    other_house = save_property(session, owner, [property_scan(session, sample.scan)])
    someone_elses = write_memo(client, house, OTHER_PERSON)
    of_other_house = write_memo(client, other_house, PERSON)

    for memo_id in (someone_elses, of_other_house):
        assert send(client, house, PERSON, memo_ids=[memo_id]).status_code == 404
    assert received(client) == []


def test_deleting_a_memo_removes_its_quote(client: TestClient, house: Property):
    memo_id = write_memo(client, house, PERSON)
    send(client, house, PERSON, "ここです", memo_ids=[memo_id])

    assert client.delete(f"/api/memos/{memo_id}", headers=PERSON).status_code == 204
    assert read(client, house, PERSON)[0]["memos"] == []
    address = f"/api/companies/me/quoted-memos/{memo_id}/thumbnail"
    assert client.get(address, headers=OWNER).status_code == 404


@pytest.mark.parametrize(
    ("files", "status"),
    [
        ([("メモ.txt", b"plain text")], 415),
        ([(f"{number}.png", PNG) for number in range(6)], 413),
    ],
    ids=["PDF でも画像でもない", "6 つ"],
)
def test_unusable_files_are_refused(
    client: TestClient, house: Property, uploads: Path, files: list[tuple[str, bytes]], status: int
):
    assert send(client, house, PERSON, "質問です", files).status_code == status
    assert received(client) == []
    assert saved_files(uploads) == []


def test_large_file_is_refused(
    client: TestClient, house: Property, uploads: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr("app.inquiries.attachments.MAX_FILE_BYTES", len(PNG) - 1)

    assert send(client, house, PERSON, files=[("間取り.png", PNG)]).status_code == 413
    assert saved_files(uploads) == []


def test_no_file_is_kept_when_the_reply_cannot_be_read(
    client: TestClient, house: Property, uploads: Path
):
    link = client.post(
        f"/api/companies/me/properties/{house.id}/viewing-links", headers=OWNER
    ).json()
    visitor = {"Authorization": f"Bearer viewing-link:{link['token']}:{link['password']}"}
    assert send(client, house, visitor, "質問です").status_code == 201
    client.post(f"/api/companies/me/viewing-links/{link['id']}/disable", headers=OWNER)

    assert reply(client, house, files=[("見積書.pdf", PDF)]).status_code == 409
    assert saved_files(uploads) == []
