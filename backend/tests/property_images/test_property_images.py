"""会社が、物件に画像を足し、物件を見てよい人が見る。"""

from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.properties.models import Property, PropertyImage
from app.property_images import attachments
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


def add(client: TestClient, house: Property, content: bytes, headers: Any = OWNER) -> Any:
    files = {"file": ("外観.jpg", content)}
    return client.post(f"{OWN_PROPERTIES}/{house.id}/images", files=files, headers=headers)


def delete(client: TestClient, number: int, headers: Any = OWNER) -> Any:
    return client.delete(f"/api/companies/me/property-images/{number}", headers=headers)


def image_ids(client: TestClient) -> list[int]:
    [listed] = client.get(OWN_PROPERTIES, headers=OWNER).json()
    return listed["image_ids"]


def see(client: TestClient, number: int, headers: Any = OWNER, size: str = "") -> Any:
    return client.get(f"/api/property-images/{number}{size}", headers=headers)


def saved_files(folder: Path) -> list[Path]:
    return [path for path in folder.rglob("*") if path.is_file()]


@pytest.mark.parametrize("kind", ["JPEG", "PNG", "WEBP"])
@pytest.mark.parametrize(
    ("size", "large", "small"),
    [
        ((4000, 3000), (2560, 1920), (1280, 960)),
        ((3000, 4000), (1920, 2560), (960, 1280)),
    ],
)
def test_added_image_is_shown_in_two_sizes(
    client: TestClient,
    house: Property,
    kind: str,
    size: tuple[int, int],
    large: tuple[int, int],
    small: tuple[int, int],
):
    assert image_ids(client) == []
    assert add(client, house, picture(size, kind)).status_code == 204

    [number] = image_ids(client)
    for path, shown_size in (("", large), ("/thumbnail", small)):
        response = see(client, number, size=path)
        assert response.headers["Content-Type"] == "image/jpeg"
        assert response.headers["Cache-Control"] == "no-store"
        with Image.open(BytesIO(response.content)) as shown:
            assert shown.size == shown_size


def test_images_are_listed_in_the_order_they_were_added(client: TestClient, house: Property):
    for width in (300, 200, 100):
        add(client, house, picture((width, 50)))

    numbers = image_ids(client)

    widths = [Image.open(BytesIO(see(client, number).content)).width for number in numbers]
    assert widths == [300, 200, 100]
    [listed] = client.get("/api/properties", headers=PERSON).json()
    assert listed["image_ids"] == numbers


def test_where_the_photo_was_taken_is_not_kept(client: TestClient, house: Property, uploads: Path):
    exif = Image.Exif()
    exif.get_ifd(0x8825)[1] = "N"
    exif[0x0110] = "見本のカメラ"
    add(client, house, picture(exif=exif))

    # 元の画像も残らない
    [saved] = saved_files(uploads)
    with Image.open(saved) as image:
        assert dict(image.getexif()) == {}


def test_deleting_an_image_leaves_the_others(client: TestClient, house: Property, uploads: Path):
    for _ in range(2):
        add(client, house, picture((300, 600)))
    first, second = image_ids(client)
    for number in (first, second):
        see(client, number, size="/thumbnail")
    assert len(saved_files(uploads)) == 4

    assert delete(client, first).status_code == 204

    assert image_ids(client) == [second]
    assert see(client, first).status_code == 404
    assert delete(client, first).status_code == 404
    # 小さい画像も一緒に消える
    assert len(saved_files(uploads)) == 2
    assert see(client, second).status_code == 200


def test_number_of_images_is_limited(
    client: TestClient, house: Property, uploads: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(attachments, "MAX_IMAGES", 2)
    for _ in range(2):
        add(client, house, picture((300, 600)))

    response = add(client, house, picture((300, 600)))

    assert response.status_code == 409
    assert response.json() == {"detail": "画像は、2 枚までです"}
    assert len(image_ids(client)) == len(saved_files(uploads)) == 2


def test_image_in_another_storage_is_left_alone(
    client: TestClient, session: Session, house: Property, uploads: Path
):
    """ブランチの DB には、main の画像を指す行がある。"""
    add(client, house, picture())
    row = session.scalars(select(PropertyImage)).one()
    session.add(StorageRoot(name="よそ", storage="local", location="よそ"))
    session.flush()
    row.root = "よそ"
    session.commit()

    assert see(client, row.id).status_code == 404
    assert see(client, row.id, size="/thumbnail").status_code == 404
    assert delete(client, row.id).status_code == 204

    assert len(saved_files(uploads)) == 1


@pytest.mark.parametrize(
    ("content", "status"),
    [
        (b"%PDF-1.7\n...", 415),
        (b"<svg></svg>", 415),
        (b"\x89PNG\r\n\x1a\n...", 415),
        (picture(), 413),
    ],
)
def test_wrong_file_is_refused(
    client: TestClient,
    house: Property,
    uploads: Path,
    monkeypatch: pytest.MonkeyPatch,
    content: bytes,
    status: int,
):
    monkeypatch.setattr(attachments, "MAX_IMAGE_BYTES", 1000)

    assert add(client, house, content).status_code == status

    assert image_ids(client) == []
    assert saved_files(uploads) == []


@pytest.mark.parametrize(
    ("listing", "statuses"),
    [
        (LISTED, [200, 200, 200]),
        (UNPUBLISHED, [200, 404, 404]),
        (NOT_LISTED_YET, [200, 404, 404]),
    ],
)
@pytest.mark.parametrize("size", ["", "/thumbnail"])
def test_only_those_who_may_see_the_property_see_its_images(
    client: TestClient,
    session: Session,
    house: Property,
    size: str,
    listing: dict[str, Any],
    statuses: list[int],
):
    add(client, house, picture())
    for name, value in listing.items():
        setattr(house, name, value)
    session.commit()

    [number] = image_ids(client)
    viewers = (OWNER, ANOTHER_COMPANY, PERSON)
    assert [see(client, number, viewer, size).status_code for viewer in viewers] == statuses
    assert see(client, number, None, size).status_code == 401


@pytest.mark.parametrize(
    ("headers", "status"), [(None, 401), (PERSON, 403), (ANOTHER_COMPANY, 404)]
)
def test_only_the_owner_can_add_or_delete(
    client: TestClient, house: Property, headers: Any, status: int
):
    add(client, house, picture())
    [number] = image_ids(client)

    assert add(client, house, picture(), headers).status_code == status
    assert delete(client, number, headers).status_code == status

    assert image_ids(client) == [number]


def test_document_files_cannot_be_read_as_images(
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
    add(client, house, picture())
    listed = session.scalars(select(PropertyImage)).one().id
    hidden_house = save_property(session, owner, [], **UNPUBLISHED)
    add(client, hidden_house, picture())
    hidden = session.scalars(
        select(PropertyImage.id).where(PropertyImage.property_id == hidden_house.id)
    ).one()

    readable = [
        number
        for number in {file["id"], document.json()["id"], house.id, hidden_house.id, listed, hidden}
        if see(client, number, PERSON).status_code == 200
    ]

    assert readable == [listed]
