"""会社が、物件のサムネイルを選び、物件を見てよい人が見る。"""

from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.properties.models import Property, PropertyThumbnail
from app.property_thumbnails import saving
from app.scans.models import StorageRoot
from tests.cognito_tokens import login_as
from tests.sample_property import LISTED, NOT_LISTED_YET, UNPUBLISHED, save_property

pytestmark = pytest.mark.usefixtures("cognito_keys")

PERSON = login_as("person-1")
OWNER = login_as("company-1", groups=["company"])
ANOTHER_COMPANY = login_as("company-2", groups=["company"])
OWN_PROPERTIES = "/api/companies/me/properties"


@pytest.fixture
def house(session: Session, owner: Company, uploads: Path) -> Property:
    return save_property(session, owner, [])


def picture(size: tuple[int, int] = (4000, 3000), kind: str = "JPEG", **options: Any) -> bytes:
    content = BytesIO()
    Image.new("RGB", size, "red").save(content, kind, **options)
    return content.getvalue()


def choose(client: TestClient, house: Property, content: bytes, headers: Any = OWNER) -> Any:
    files = {"file": ("外観.jpg", content)}
    return client.put(f"{OWN_PROPERTIES}/{house.id}/thumbnail", files=files, headers=headers)


def thumbnail_id(client: TestClient) -> int | None:
    [listed] = client.get(OWN_PROPERTIES, headers=OWNER).json()
    return listed["thumbnail_id"]


def see(client: TestClient, number: int | None, headers: Any = OWNER) -> Any:
    return client.get(f"/api/property-thumbnails/{number}", headers=headers)


def saved_files(folder: Path) -> list[Path]:
    return [path for path in folder.rglob("*") if path.is_file()]


@pytest.mark.parametrize("kind", ["JPEG", "PNG", "WEBP"])
@pytest.mark.parametrize(
    ("size", "shown_size"), [((4000, 3000), (1280, 960)), ((3000, 4000), (960, 1280))]
)
def test_chosen_image_is_shown_small(
    client: TestClient,
    house: Property,
    kind: str,
    size: tuple[int, int],
    shown_size: tuple[int, int],
):
    assert thumbnail_id(client) is None
    assert choose(client, house, picture(size, kind)).status_code == 204

    response = see(client, thumbnail_id(client))

    assert response.headers["Content-Type"] == "image/jpeg"
    assert response.headers["Cache-Control"] == "no-store"
    with Image.open(BytesIO(response.content)) as shown:
        assert shown.size == shown_size
    [listed] = client.get("/api/properties", headers=PERSON).json()
    assert listed["thumbnail_id"] == thumbnail_id(client)


def test_where_the_photo_was_taken_is_not_kept(client: TestClient, house: Property, uploads: Path):
    exif = Image.Exif()
    exif.get_ifd(0x8825)[1] = "N"
    exif[0x0110] = "見本のカメラ"
    choose(client, house, picture(exif=exif))

    # 元の画像も残らない
    [saved] = saved_files(uploads)
    with Image.open(saved) as image:
        assert dict(image.getexif()) == {}


def test_replacing_deletes_the_old_image(client: TestClient, house: Property, uploads: Path):
    choose(client, house, picture())
    old = thumbnail_id(client)
    [old_file] = saved_files(uploads)

    choose(client, house, picture((300, 600)))

    [new_file] = saved_files(uploads)
    assert new_file != old_file
    assert see(client, old).status_code == 404
    assert see(client, thumbnail_id(client)).content == new_file.read_bytes()


def test_thumbnail_can_be_removed(client: TestClient, house: Property, uploads: Path):
    choose(client, house, picture())
    removed = thumbnail_id(client)
    url = f"{OWN_PROPERTIES}/{house.id}/thumbnail"

    # 外したあとで、もう一度外しても、同じ返事にする
    for _ in range(2):
        assert client.delete(url, headers=OWNER).status_code == 204

    assert thumbnail_id(client) is None
    assert see(client, removed).status_code == 404
    assert saved_files(uploads) == []


def test_image_in_another_storage_is_left_alone(
    client: TestClient, session: Session, house: Property, uploads: Path
):
    """ブランチの DB には、main の画像を指す行がある。"""
    choose(client, house, picture())
    row = session.scalars(select(PropertyThumbnail)).one()
    [file] = saved_files(uploads)
    row.root = save_another_root(session)
    session.commit()

    assert see(client, row.id).status_code == 404
    choose(client, house, picture((300, 600)))

    assert file in saved_files(uploads)


def save_another_root(session: Session) -> str:
    session.add(StorageRoot(name="よそ", storage="local", location="よそ"))
    session.flush()
    return "よそ"


@pytest.mark.parametrize(
    ("content", "status"),
    [
        (b"%PDF-1.7\n...", 415),
        (b"<svg></svg>", 415),
        (b"\x89PNG\r\n\x1a\n...", 415),
        (picture(), 413),
    ],
)
def test_wrong_file_is_refused_and_the_old_image_stays(
    client: TestClient,
    house: Property,
    uploads: Path,
    monkeypatch: pytest.MonkeyPatch,
    content: bytes,
    status: int,
):
    choose(client, house, picture((300, 600)))
    before = thumbnail_id(client), saved_files(uploads)
    monkeypatch.setattr(saving, "MAX_IMAGE_BYTES", 1000)

    assert choose(client, house, content).status_code == status

    assert (thumbnail_id(client), saved_files(uploads)) == before


@pytest.mark.parametrize(
    ("listing", "statuses"),
    [
        (LISTED, [200, 200, 200]),
        (UNPUBLISHED, [200, 404, 404]),
        (NOT_LISTED_YET, [200, 404, 404]),
    ],
)
def test_only_those_who_may_see_the_property_see_its_thumbnail(
    client: TestClient,
    session: Session,
    house: Property,
    listing: dict[str, Any],
    statuses: list[int],
):
    choose(client, house, picture())
    for name, value in listing.items():
        setattr(house, name, value)
    session.commit()

    number = thumbnail_id(client)
    viewers = (OWNER, ANOTHER_COMPANY, PERSON)
    assert [see(client, number, viewer).status_code for viewer in viewers] == statuses
    assert see(client, number, None).status_code == 401


@pytest.mark.parametrize(
    ("headers", "status"), [(None, 401), (PERSON, 403), (ANOTHER_COMPANY, 404)]
)
def test_only_the_owner_can_choose_or_remove(
    client: TestClient, house: Property, headers: Any, status: int
):
    choose(client, house, picture())
    before = thumbnail_id(client)

    assert choose(client, house, picture(), headers).status_code == status
    url = f"{OWN_PROPERTIES}/{house.id}/thumbnail"
    assert client.delete(url, headers=headers).status_code == status

    assert thumbnail_id(client) == before


def test_document_files_cannot_be_read_as_thumbnails(
    client: TestClient, session: Session, owner: Company, house: Property
):
    """公開中の物件でも、資料のファイルと、公開していない物件の画像は、この道から読めない。"""
    documents = f"{OWN_PROPERTIES}/{house.id}/documents"
    document = client.post(documents, json={"title": "外観", "body_md": None}, headers=OWNER)
    file = client.post(
        f"/api/companies/me/property-documents/{document.json()['id']}/files",
        files={"file": ("外観.jpg", picture())},
        headers=OWNER,
    ).json()
    choose(client, house, picture())
    listed = session.scalars(select(PropertyThumbnail)).one().id
    hidden_house = save_property(session, owner, [], **UNPUBLISHED)
    choose(client, hidden_house, picture())
    hidden = session.scalars(
        select(PropertyThumbnail.id).where(PropertyThumbnail.property_id == hidden_house.id)
    ).one()

    readable = [
        number
        for number in {file["id"], document.json()["id"], house.id, hidden_house.id, listed, hidden}
        if see(client, number, PERSON).status_code == 200
    ]

    assert readable == [listed]
