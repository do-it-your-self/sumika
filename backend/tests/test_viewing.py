"""ログインした人が、物件を選んで、内見を始める。"""

import math
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.properties.models import Property, PropertyScan
from app.scans.models import FileRef, Scan
from app.scene.models import Level
from tests.cognito_tokens import login_as
from tests.sample_scan import SampleScan, save, save_entity, save_fact, save_sample_scan

pytestmark = pytest.mark.usefixtures("cognito_keys")

PERSON = login_as("person-1")
OWNER = login_as("company-1", groups=["company"])
ANOTHER_COMPANY = login_as("company-2", groups=["company"])
# 会社のグループから外された人
FORMER_COMPANY = login_as("company-1")

NOW = datetime.now(UTC)
LISTED = {"published": True, "listed_at": NOW - timedelta(days=1)}
NOT_LISTED_YET = {"published": True, "listed_at": NOW + timedelta(days=1)}
UNPUBLISHED = {"published": False, "listed_at": NOW - timedelta(days=1)}


@pytest.fixture
def owner(session: Session) -> Company:
    save(session, Company(cognito_sub="company-2", name="見本ホーム"))
    return save(session, Company(cognito_sub="company-1", name="見本不動産"))


def property_scan(session: Session, scan: Scan, is_default: bool = True) -> PropertyScan:
    splat = session.scalars(
        select(FileRef).where(FileRef.scan_id == scan.id, FileRef.role == "splat")
    ).one()
    return PropertyScan(
        scan_id=scan.id, splat_file_id=splat.id, label=scan.name, is_default=is_default
    )


def save_property(
    session: Session, owner: Company, scans: list[PropertyScan], **changes: Any
) -> Property:
    columns = {
        "name": "見本レジデンス 101",
        "address": "見本県見本市 1-2-3",
        "deal_type": "rent",
        "price_yen": 98000,
        "layout": "2LDK",
        "floor_area_m2": 64.8,
    }
    saved = save(
        session, Property(company_id=owner.id, scans=scans, **(columns | LISTED | changes))
    )
    session.commit()
    return saved


@pytest.mark.parametrize("viewer", [PERSON, OWNER, ANOTHER_COMPANY])
def test_only_listed_properties_can_be_chosen_newest_first(
    client: TestClient,
    session: Session,
    sample: SampleScan,
    owner: Company,
    viewer: dict[str, str],
):
    for name, changes in (
        ("先に掲載", LISTED | {"listed_at": NOW - timedelta(days=2)}),
        ("掲載の前", NOT_LISTED_YET),
        ("非公開", UNPUBLISHED),
        ("後で掲載", LISTED),
    ):
        save_property(session, owner, [property_scan(session, sample.scan)], name=name, **changes)

    properties = client.get("/api/properties", headers=viewer).json()

    assert [row["name"] for row in properties] == ["後で掲載", "先に掲載"]


def test_viewing_starts_level_where_the_first_photo_was_taken(
    client: TestClient, session: Session, sample: SampleScan, owner: Company
):
    # 左へ 90 度回ってから、30 度うつむいて撮った
    turn, tilt = math.radians(90) / 2, math.radians(-30) / 2
    photo = sample.front_photo
    photo.qw, photo.qx = math.cos(tilt) * math.cos(turn), math.sin(tilt) * math.cos(turn)
    photo.qy, photo.qz = math.cos(tilt) * math.sin(turn), math.sin(tilt) * math.sin(turn)
    house = save_property(session, owner, [property_scan(session, sample.scan)])

    response = client.get(f"/api/properties/{house.id}/viewing", headers=PERSON)

    assert response.json() == {
        "property_name": "見本レジデンス 101",
        "scan_key": sample.scan.key,
        "start": {"x": 1, "y": 0, "z": 0, "yaw": pytest.approx(math.pi / 2), "pitch": 0},
    }


def test_eyes_are_at_standing_height_above_the_lowest_indoor_floor(
    client: TestClient, session: Session, sample: SampleScan, owner: Company
):
    """最初の写真が外で撮ったものでも、家に入ったときに、ふつうの目の高さになる。"""
    save_fact(session, sample.level.entity_id, "level.kind", "outdoor_ground")
    for number, height in enumerate((3.5, 0.5)):
        entity = save_entity(session, sample.scan.id, "level", f"level:floor-{number}")
        save(session, Level(scan_id=sample.scan.id, entity_id=entity.id))
        save_fact(session, entity.id, "level.kind", "indoor_floor")
        save_fact(session, entity.id, "level.height_m", height, unit="m")
    house = save_property(session, owner, [property_scan(session, sample.scan)])

    viewing = client.get(f"/api/properties/{house.id}/viewing", headers=PERSON).json()

    assert viewing["start"]["y"] == 2


def test_viewing_shows_the_default_scan(
    client: TestClient, session: Session, sample: SampleScan, owner: Company, image_dir: Path
):
    another = save_sample_scan(session, "another-house", image_dir)
    another.front_photo.tx = -3
    shown_first = property_scan(session, another.scan)
    session.get(FileRef, shown_first.splat_file_id).path = "another.sog"
    (image_dir / "another.sog").write_bytes(b"another house")
    scans = [property_scan(session, sample.scan, is_default=False), shown_first]
    house = save_property(session, owner, scans)

    viewing = client.get(f"/api/properties/{house.id}/viewing", headers=PERSON).json()
    splat = client.get(f"/api/properties/{house.id}/splat", headers=PERSON)

    assert viewing["scan_key"] == "another-house"
    assert viewing["start"]["x"] == 7
    assert splat.content == b"another house"
    # 次にこのブラウザーを使う人が、保存されたものを取り出せないようにする
    assert splat.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("path", ["viewing", "splat"])
@pytest.mark.parametrize(
    ("changes", "viewer", "status"),
    [
        (LISTED, PERSON, 200),
        (LISTED, ANOTHER_COMPANY, 200),
        (LISTED, None, 401),
        (UNPUBLISHED, OWNER, 200),
        (UNPUBLISHED, ANOTHER_COMPANY, 404),
        (UNPUBLISHED, FORMER_COMPANY, 404),
        (UNPUBLISHED, PERSON, 404),
        (UNPUBLISHED, None, 401),
        (NOT_LISTED_YET, OWNER, 200),
        (NOT_LISTED_YET, PERSON, 404),
    ],
)
def test_unlisted_property_is_shown_only_to_its_owner(
    client: TestClient,
    session: Session,
    sample: SampleScan,
    owner: Company,
    image_dir: Path,
    path: str,
    changes: dict[str, Any],
    viewer: dict[str, str] | None,
    status: int,
):
    (image_dir / "splat").write_bytes(b"house")
    house = save_property(session, owner, [property_scan(session, sample.scan)], **changes)

    response = client.get(f"/api/properties/{house.id}/{path}", headers=viewer)

    assert response.status_code == status


def test_unlisted_and_unknown_properties_look_the_same(
    client: TestClient, session: Session, sample: SampleScan, owner: Company
):
    """公開していない物件があることを、ほかの人に知らせない。"""
    house = save_property(session, owner, [property_scan(session, sample.scan)], **UNPUBLISHED)

    unlisted = client.get(f"/api/properties/{house.id}/viewing", headers=PERSON)
    unknown = client.get("/api/properties/0/viewing", headers=PERSON)

    assert (unlisted.status_code, unlisted.json()) == (unknown.status_code, unknown.json())


def test_login_is_required_to_see_the_list(client: TestClient):
    assert client.get("/api/properties").status_code == 401
