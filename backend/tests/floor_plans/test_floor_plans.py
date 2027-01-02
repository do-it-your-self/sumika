"""会社が、資料に添えた間取り図の画像を家に重ね、内見する人が見る。"""

from io import BytesIO
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.properties.models import Property
from tests.cognito_tokens import login_as
from tests.sample_property import property_scan, save_property
from tests.sample_scan import SampleScan

pytestmark = pytest.mark.usefixtures("cognito_keys", "uploads")

PERSON = login_as("person-1")
OWNER = login_as("company-1", groups=["company"])
ANOTHER_COMPANY = login_as("company-2", groups=["company"])
PINS = [
    {"on_image": [0.1, 0.1], "on_floor": [0, 0]},
    {"on_image": [0.9, 0.5], "on_floor": [8, 4]},
]


@pytest.fixture
def house(session: Session, sample: SampleScan, owner: Company) -> Property:
    return save_property(session, owner, [property_scan(session, sample.scan)])


def plans_url(house: Property) -> str:
    return f"/api/companies/me/properties/{house.id}/floor-plans"


def draw_image(color: str) -> bytes:
    encoded = BytesIO()
    Image.new("RGB", (40, 20), color).save(encoded, "PNG")
    return encoded.getvalue()


def attach(client: TestClient, house: Property, name: str, content: bytes) -> dict[str, Any]:
    """新しい資料を作り、ファイルを添える。"""
    document = client.post(
        f"/api/companies/me/properties/{house.id}/documents",
        json={"title": name, "body_md": None},
        headers=OWNER,
    ).json()
    file = client.post(
        f"/api/companies/me/property-documents/{document['id']}/files",
        files={"file": (name, content)},
        headers=OWNER,
    ).json()
    return {"document_id": document["id"], "file_id": file["id"]}


def draw_pdf(*colors: str) -> bytes:
    """1 色で塗ったページを、色の数だけ並べた PDF。"""
    first, *others = (Image.new("RGB", (40, 20), color) for color in colors)
    encoded = BytesIO()
    first.save(encoded, "PDF", save_all=True, append_images=others)
    return encoded.getvalue()


def place(file_id: int, floor_height_m: float = 0, page_number: int = 1) -> dict[str, Any]:
    return {
        "floor_height_m": floor_height_m,
        "file_id": file_id,
        "page_number": page_number,
        "pins": PINS,
    }


def shown_plans(client: TestClient, house: Property) -> list[dict[str, Any]]:
    return client.get(f"/api/properties/{house.id}/map", headers=PERSON).json()["floor_plans"]


def test_image_in_the_documents_is_shown_on_the_map(client: TestClient, house: Property):
    file_id = attach(client, house, "間取り図.png", draw_image("red"))["file_id"]

    saved = client.put(plans_url(house), json=[place(file_id), place(file_id, 3)], headers=OWNER)

    assert saved.json() == [place(file_id), place(file_id, 3)]
    drawing = client.get(plans_url(house), headers=OWNER).json()
    assert drawing["candidates"] == [
        {"file_id": file_id, "original_name": "間取り図.png", "content_type": "image/png"}
    ]
    assert drawing["floor_plans"] == saved.json()
    ground, _ = shown_plans(client, house)
    assert ground == {"id": ground["id"], "floor_height_m": 0, "pins": PINS}
    for url, login in (
        (f"/api/properties/{house.id}/map/floor-plans/{ground['id']}/image", PERSON),
        (f"{plans_url(house)}/candidates/{file_id}/image", OWNER),
    ):
        response = client.get(url, headers=login)
        assert response.headers["cache-control"] == "no-store"
        with Image.open(BytesIO(response.content)) as image:
            assert image.size == (40, 20)
            assert image.getpixel((5, 5))[0] > 200


def test_saving_replaces_the_plans_placed_before(client: TestClient, house: Property):
    file_id = attach(client, house, "間取り図.png", draw_image("red"))["file_id"]
    client.put(plans_url(house), json=[place(file_id)], headers=OWNER)

    client.put(plans_url(house), json=[place(file_id, 3)], headers=OWNER)

    assert [plan["floor_height_m"] for plan in shown_plans(client, house)] == [3]


@pytest.mark.parametrize(
    "removed", ["property-document-files/{file_id}", "property-documents/{document_id}"]
)
def test_plan_is_gone_when_its_image_is_removed(client: TestClient, house: Property, removed: str):
    attached = attach(client, house, "間取り図.png", draw_image("red"))
    client.put(plans_url(house), json=[place(attached["file_id"])], headers=OWNER)

    deleted = client.delete(f"/api/companies/me/{removed.format(**attached)}", headers=OWNER)

    assert deleted.status_code == 204
    assert shown_plans(client, house) == []


@pytest.mark.parametrize(
    ("viewer", "status"), [(None, 401), (PERSON, 403), (ANOTHER_COMPANY, 404), (OWNER, 200)]
)
def test_only_the_owner_can_place_plans(
    client: TestClient, house: Property, viewer: dict[str, str] | None, status: int
):
    file_id = attach(client, house, "間取り図.png", draw_image("red"))["file_id"]

    answers = [
        client.get(plans_url(house), headers=viewer),
        client.get(f"{plans_url(house)}/candidates/{file_id}/image", headers=viewer),
        client.put(plans_url(house), json=[place(file_id)], headers=viewer),
    ]

    assert [answer.status_code for answer in answers] == [status] * 3


def test_only_images_of_the_property_can_be_placed(
    client: TestClient, session: Session, house: Property, owner: Company, sample: SampleScan
):
    neighbor = save_property(session, owner, [property_scan(session, sample.scan)])
    elsewhere = attach(client, neighbor, "隣の家.png", draw_image("red"))["file_id"]

    url = f"{plans_url(house)}/candidates/{elsewhere}"
    answers = [
        client.put(plans_url(house), json=[place(elsewhere)], headers=OWNER),
        client.get(f"{url}/image", headers=OWNER),
        client.get(f"{url}/thumbnail", headers=OWNER),
        client.get(f"{url}/pages", headers=OWNER),
    ]
    assert [answer.status_code for answer in answers] == [404] * 4


def test_one_page_of_a_pdf_is_shown_on_the_map(client: TestClient, house: Property):
    file_id = attach(client, house, "図面.pdf", draw_pdf("red", "blue"))["file_id"]
    url = f"{plans_url(house)}/candidates/{file_id}"

    pages = client.get(f"{url}/pages", headers=OWNER)
    saved = client.put(plans_url(house), json=[place(file_id, page_number=2)], headers=OWNER)

    assert pages.json() == {"page_count": 2}
    assert saved.status_code == 200
    [plan] = shown_plans(client, house)
    for image_url, login in (
        (f"/api/properties/{house.id}/map/floor-plans/{plan['id']}/image", PERSON),
        (f"{url}/image?page=2", OWNER),
    ):
        with Image.open(BytesIO(client.get(image_url, headers=login).content)) as image:
            red, _, blue = image.getpixel((image.width // 2, image.height // 2))
            assert blue > 200 > red


def test_every_page_has_a_thumbnail_to_choose_from(client: TestClient, house: Property):
    file_id = attach(client, house, "図面.pdf", draw_pdf("red", "blue"))["file_id"]
    url = f"{plans_url(house)}/candidates/{file_id}/thumbnail"

    colors = []
    for page in (1, 2):
        response = client.get(f"{url}?page={page}", headers=OWNER)
        with Image.open(BytesIO(response.content)) as image:
            assert max(image.size) == 480
            colors.append(image.getpixel((image.width // 2, image.height // 2)))

    (red, _, _), (_, _, blue) = colors
    assert min(red, blue) > 200


def test_building_floors_come_from_the_property_information(
    client: TestClient, session: Session, house: Property
):
    def building_floors() -> int | None:
        return client.get(plans_url(house), headers=OWNER).json()["building_floors"]

    assert building_floors() is None

    house.overview = {"building_floors": 2}
    session.commit()
    assert building_floors() == 2


@pytest.mark.parametrize("name", ["間取り図.png", "図面.pdf"])
def test_a_page_that_does_not_exist_is_refused(client: TestClient, house: Property, name: str):
    contents = {"間取り図.png": draw_image("red"), "図面.pdf": draw_pdf("red")}
    file_id = attach(client, house, name, contents[name])["file_id"]

    saved = client.put(plans_url(house), json=[place(file_id, page_number=2)], headers=OWNER)

    assert saved.status_code == 404


def test_the_plan_is_shown_to_those_who_can_view_the_house(
    client: TestClient, session: Session, house: Property, owner: Company, sample: SampleScan
):
    file_id = attach(client, house, "間取り図.png", draw_image("red"))["file_id"]
    client.put(plans_url(house), json=[place(file_id)], headers=OWNER)
    [plan] = shown_plans(client, house)
    neighbor = save_property(session, owner, [property_scan(session, sample.scan)])

    def status_of(shown: Property, viewer: dict[str, str] | None) -> int:
        url = f"/api/properties/{shown.id}/map/floor-plans/{plan['id']}/image"
        return client.get(url, headers=viewer).status_code

    assert [status_of(house, viewer) for viewer in (None, PERSON)] == [401, 200]
    assert status_of(neighbor, PERSON) == 404

    house.published = False
    session.commit()
    viewers = (OWNER, PERSON, ANOTHER_COMPANY)
    assert [status_of(house, viewer) for viewer in viewers] == [200, 404, 404]


def test_images_that_are_not_chosen_are_kept_from_viewers(client: TestClient, house: Property):
    before = attach(client, house, "前の間取り図.png", draw_image("red"))["file_id"]
    chosen = attach(client, house, "間取り図.png", draw_image("blue"))["file_id"]

    def place_and_find_image(file_id: int) -> str:
        client.put(plans_url(house), json=[place(file_id)], headers=OWNER)
        [plan] = shown_plans(client, house)
        return f"/api/properties/{house.id}/map/floor-plans/{plan['id']}/image"

    before_url = place_and_find_image(before)
    chosen_url = place_and_find_image(chosen)

    # 選び直すと、前の画像は見られなくなる
    assert client.get(before_url, headers=PERSON).status_code == 404
    with Image.open(BytesIO(client.get(chosen_url, headers=PERSON).content)) as image:
        red, _, blue = image.getpixel((5, 5))
        assert blue > 200 > red
    for url in (
        f"/api/companies/me/properties/{house.id}/documents",
        f"{plans_url(house)}/candidates/{before}/image",
    ):
        assert client.get(url, headers=PERSON).status_code == 403


def test_pins_on_the_same_place_are_refused(client: TestClient, house: Property):
    file_id = attach(client, house, "間取り図.png", draw_image("red"))["file_id"]

    saved = client.put(
        plans_url(house), json=[{**place(file_id), "pins": [PINS[0], PINS[0]]}], headers=OWNER
    )

    assert saved.status_code == 422


def test_broken_image_is_told(client: TestClient, house: Property):
    file_id = attach(client, house, "壊れた図.png", b"\x89PNG\r\n\x1a\n...")["file_id"]

    image = client.get(f"{plans_url(house)}/candidates/{file_id}/image", headers=OWNER)

    assert (image.status_code, image.json()["detail"]) == (
        415,
        "ファイルが壊れていて、開けません",
    )
