"""家の 3DGS から階を判定し、会社がそれを直すと、間取り図と部屋が付いてくる。"""

import json
import math
from io import BytesIO
from pathlib import Path
from typing import Any
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.floor_plans.models import FloorPlan
from app.floors.floor_detection import find_floor_levels
from app.objects.models import Label
from app.properties.models import Property
from app.property_documents.models import PropertyDocument, PropertyDocumentFile
from app.rooms.models import Room
from app.scans.models import StorageRoot
from tests.cognito_tokens import login_as
from tests.sample_property import NOW, property_scan, save_property
from tests.sample_scan import SampleScan, save

pytestmark = pytest.mark.usefixtures("cognito_keys")

PERSON = login_as("person-1")
OWNER = login_as("company-1", groups=["company"])
ANOTHER_COMPANY = login_as("company-2", groups=["company"])
FLOOR = 9
OUTLINE = [[0, 1], [2, 1], [2, -3], [0, -3]]


@pytest.fixture
def house(session: Session, sample: SampleScan, owner: Company, image_dir: Path) -> Property:
    """3DGS から、高さ 0 と 3 の 2 つの階が判定される家。"""
    label_set_id = sample.window.label_set_id
    save(
        session,
        Label(label_set_id=label_set_id, label_id=FLOOR, name="floor", ja="床", kind="surface"),
    )
    # 床のほかに、地面（ラベルは 0）が高さ -1 にある
    save_splats(image_dir, [(0, FLOOR)] * 4 + [(3, FLOOR)] * 3 + [(-1, 0)] * 9)
    return save_property(session, owner, [property_scan(session, sample.scan)])


def save_splats(image_dir: Path, splats: list[tuple[float, int]]) -> None:
    """高さとラベルだけを持つ、見本の Splat（SOG）。"""
    largest = math.log1p(4)
    halves = [bytearray(), bytearray()]
    for height, _ in splats:
        logarithm = math.copysign(math.log1p(abs(height)), height)
        value = round((logarithm + largest) / (largest * 2) * 65535)
        halves[0] += bytes([0, value & 255, 0])
        halves[1] += bytes([0, value >> 8, 0])
    files = ["means_l.webp", "means_u.webp"]
    means = {"mins": [-largest] * 3, "maxs": [largest] * 3, "files": files}
    with ZipFile(image_dir / "splat", "w") as sog:
        sog.writestr("meta.json", json.dumps({"means": means}))
        for name, pixels in zip(files, halves, strict=True):
            encoded = BytesIO()
            image = Image.frombytes("RGB", (len(splats), 1), bytes(pixels))
            image.save(encoded, "WEBP", lossless=True)
            sog.writestr(name, encoded.getvalue())
    (image_dir / "splat_labels").write_bytes(bytes(label for _, label in splats))


def floors_url(house: Property) -> str:
    return f"/api/companies/me/properties/{house.id}/floors"


def edited(height_m: float, previous_height_m: float | None = None) -> dict[str, float | None]:
    return {"height_m": height_m, "previous_height_m": previous_height_m}


def floor(height_m: float, has_floor_plan: bool = False, room_count: int = 0) -> dict[str, Any]:
    return {"height_m": height_m, "has_floor_plan": has_floor_plan, "room_count": room_count}


def draw_room(session: Session, house: Property, name: str, height: float) -> None:
    save(
        session,
        Room(property_scan_id=house.scans[0].id, name=name, floor_height_m=height, outline=OUTLINE),
    )


def place_plan(session: Session, house: Property, height: float) -> None:
    save(session, StorageRoot(name="見本", storage="local", location="見本"))
    document = save(
        session,
        PropertyDocument(property_id=house.id, title="間取り図", created_at=NOW, updated_at=NOW),
    )
    file = save(
        session,
        PropertyDocumentFile(
            document_id=document.id,
            position=0,
            original_name="間取り図.png",
            content_type="image/png",
            bytes=1,
            path="sample.png",
            root="見本",
            uploaded_at=NOW,
        ),
    )
    pins = [
        {"on_image": [0.1, 0.1], "on_floor": [0, 0]},
        {"on_image": [0.9, 0.5], "on_floor": [8, 4]},
    ]
    save(
        session,
        FloorPlan(
            property_scan_id=house.scans[0].id,
            floor_height_m=height,
            file_id=file.id,
            page_number=1,
            pins=pins,
        ),
    )


def map_of(client: TestClient, house: Property) -> Any:
    return client.get(f"/api/properties/{house.id}/map", headers=PERSON).json()


def test_floors_are_detected_once_from_the_splats(
    client: TestClient, house: Property, image_dir: Path
):
    assert client.get(floors_url(house), headers=OWNER).json() == [floor(0), floor(3)]

    (image_dir / "splat").unlink()

    assert map_of(client, house)["floor_heights_m"] == [0, 3]
    viewing = client.get(f"/api/properties/{house.id}/viewing", headers=PERSON).json()
    assert viewing["start"]["y"] == 1.5


def test_floors_are_detected_later_when_the_file_is_not_there_yet(
    client: TestClient, house: Property, image_dir: Path
):
    (image_dir / "splat").rename(image_dir / "away")
    assert map_of(client, house)["floor_heights_m"] == []

    (image_dir / "away").rename(image_dir / "splat")
    assert map_of(client, house)["floor_heights_m"] == [0, 3]


def test_a_house_without_labels_on_its_floor_starts_with_no_floors(
    client: TestClient, session: Session, sample: SampleScan, owner: Company
):
    unlabeled = save_property(session, owner, [property_scan(session, sample.scan)])
    assert client.get(floors_url(unlabeled), headers=OWNER).json() == []

    client.put(floors_url(unlabeled), json=[edited(0)], headers=OWNER)

    assert client.get(floors_url(unlabeled), headers=OWNER).json() == [floor(0)]


@pytest.mark.parametrize(
    ("heights", "floors"),
    [
        ([], []),
        # 高さが幅の境目をまたいでも、1 つの床になる
        ([0.18, 0.19, 0.21, 0.22], [0.19]),
        # 階の中の段と、わずかな粒しか無い高さは、階にしない
        ([0.0] * 50 + [0.6] * 20 + [3.0] * 30 + [-2.5] * 5, [0, 3]),
    ],
)
def test_heights_where_floor_splats_gather_are_floors(heights: list[float], floors: list[float]):
    assert find_floor_levels(heights) == floors


def test_plans_and_rooms_follow_their_floor(client: TestClient, session: Session, house: Property):
    draw_room(session, house, "リビング", 0)
    draw_room(session, house, "寝室", 3)
    # 階の判定が少しずれる前に描いたもの
    draw_room(session, house, "書斎", 3.2)
    place_plan(session, house, 2.9)

    saved = client.put(
        floors_url(house), json=[edited(4.5, 3), edited(0, 0), edited(-3)], headers=OWNER
    )

    assert saved.json() == [floor(-3), floor(0, room_count=1), floor(4.5, True, 2)]
    shown = map_of(client, house)
    assert shown["floor_heights_m"] == [-3, 0, 4.5]
    assert {room["name"]: room["floor_height_m"] for room in shown["rooms"]} == {
        "リビング": 0,
        "寝室": 4.5,
        "書斎": 4.5,
    }
    assert [plan["floor_height_m"] for plan in shown["floor_plans"]] == [4.5]


def test_what_was_on_a_removed_floor_is_gone(client: TestClient, session: Session, house: Property):
    draw_room(session, house, "リビング", 0)
    draw_room(session, house, "寝室", 3)
    place_plan(session, house, 3)

    client.put(floors_url(house), json=[edited(0, 0)], headers=OWNER)

    shown = map_of(client, house)
    assert shown["floor_heights_m"] == [0]
    assert [room["name"] for room in shown["rooms"]] == ["リビング"]
    assert shown["floor_plans"] == []


def test_slightly_different_heights_are_shown_on_the_same_floor(
    client: TestClient, session: Session, house: Property
):
    draw_room(session, house, "寝室", 3.2)
    place_plan(session, house, 2.8)

    company = f"/api/companies/me/properties/{house.id}"
    [room] = client.get(f"{company}/rooms", headers=OWNER).json()["rooms"]
    [plan] = client.get(f"{company}/floor-plans", headers=OWNER).json()["floor_plans"]
    shown = map_of(client, house)

    heights = [row["floor_height_m"] for row in (room, plan, *shown["rooms"])]
    assert [*heights, shown["floor_plans"][0]["floor_height_m"]] == [3] * 4


def test_another_property_with_the_same_scan_is_not_changed(
    client: TestClient, session: Session, house: Property, owner: Company, sample: SampleScan
):
    neighbor = save_property(session, owner, [property_scan(session, sample.scan)])

    client.put(floors_url(house), json=[edited(1, 0)], headers=OWNER)

    assert client.get(floors_url(neighbor), headers=OWNER).json() == [floor(0), floor(3)]


def test_viewing_starts_at_the_eye_height_of_the_lowest_edited_floor(
    client: TestClient, house: Property
):
    client.put(floors_url(house), json=[edited(1, 0), edited(3, 3)], headers=OWNER)

    viewing = client.get(f"/api/properties/{house.id}/viewing", headers=PERSON).json()

    assert viewing["start"]["y"] == 2.5


@pytest.mark.parametrize(
    "floors",
    [
        [],
        [edited(0, 0), edited(0.3)],
        [edited(0, 0), edited(3, 0)],
    ],
)
def test_floors_that_cannot_be_told_apart_are_refused(
    client: TestClient, house: Property, floors: list[dict[str, float | None]]
):
    response = client.put(floors_url(house), json=floors, headers=OWNER)

    assert response.status_code == 422


def test_editing_floors_that_are_already_changed_is_refused(client: TestClient, house: Property):
    client.put(floors_url(house), json=[edited(1, 0)], headers=OWNER)

    response = client.put(floors_url(house), json=[edited(2, 0)], headers=OWNER)

    assert response.status_code == 409
    assert client.get(floors_url(house), headers=OWNER).json() == [floor(1)]


@pytest.mark.parametrize(
    ("viewer", "status"), [(None, 401), (PERSON, 403), (ANOTHER_COMPANY, 404), (OWNER, 200)]
)
def test_only_the_owner_can_edit_floors(
    client: TestClient, house: Property, viewer: dict[str, str] | None, status: int
):
    answers = [
        client.get(floors_url(house), headers=viewer),
        client.put(floors_url(house), json=[edited(0, 0)], headers=viewer),
    ]

    assert [answer.status_code for answer in answers] == [status] * 2
