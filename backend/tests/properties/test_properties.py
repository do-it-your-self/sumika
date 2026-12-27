"""会社が、物件を登録して、自分の物件を見る。"""

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.photos.models import Photo
from app.properties.models import Property
from app.property_overview.schemas import PropertyOverview
from app.scans.models import FileRef, Scan
from tests.cognito_tokens import login_as
from tests.sample_scan import SampleScan, save, save_sample_scan

pytestmark = pytest.mark.usefixtures("cognito_keys", "companies")

PROPERTIES = "/api/companies/me/properties"
SHOWABLE_SCANS = "/api/companies/me/showable-scans"
COMPANY = login_as("company-1", groups=["company"])
ANOTHER_COMPANY = login_as("company-2", groups=["company"])


@pytest.fixture
def companies(session: Session) -> None:
    for cognito_sub, name in (("company-1", "見本不動産"), ("company-2", "見本ホーム")):
        save(session, Company(cognito_sub=cognito_sub, name=name))
    session.commit()


def splat_of(session: Session, scan: Scan) -> FileRef:
    return session.scalars(
        select(FileRef).where(FileRef.scan_id == scan.id, FileRef.role == "splat")
    ).one()


@pytest.fixture
def splat(session: Session, sample: SampleScan) -> FileRef:
    return splat_of(session, sample.scan)


def new_property(splat: FileRef, **changes: Any) -> dict[str, Any]:
    scan = {"splat_file_id": splat.id, "label": "1 階と 2 階", "is_default": True}
    return {
        "name": "見本レジデンス 101",
        "address": "見本県見本市 1-2-3",
        "deal_type": "rent",
        "price_yen": 98000,
        "layout": "2LDK",
        "floor_area_m2": 64.8,
        "published": False,
        "listed_at": "2027-01-10T10:00:00+09:00",
        "scans": [scan],
    } | changes


def test_registered_property_appears_in_the_list(
    client: TestClient, sample: SampleScan, splat: FileRef
):
    response = client.post(PROPERTIES, json=new_property(splat), headers=COMPANY)

    assert response.status_code == 201
    registered = response.json()
    [scan] = registered["scans"]
    assert registered["created_at"] is not None
    assert registered == {
        "id": registered["id"],
        "name": "見本レジデンス 101",
        "address": "見本県見本市 1-2-3",
        "deal_type": "rent",
        "price_yen": 98000,
        "layout": "2LDK",
        "floor_area_m2": 64.8,
        "published": False,
        "listed_at": "2027-01-10T01:00:00Z",
        "created_at": registered["created_at"],
        "updated_at": registered["created_at"],
        "scans": [
            {
                "id": scan["id"],
                "scan_id": sample.scan.id,
                "splat_file_id": splat.id,
                "label": "1 階と 2 階",
                "is_default": True,
            }
        ],
        "image_ids": [],
        "overview": PropertyOverview().model_dump(),
        "categories": [],
    }
    assert client.get(PROPERTIES, headers=COMPANY).json() == [registered]


def test_company_sees_only_its_own_properties_newest_first(
    client: TestClient, session: Session, image_dir: Path, splat: FileRef
):
    another = splat_of(session, save_sample_scan(session, "another-house", image_dir).scan)
    session.commit()
    for name, company, file in (
        ("1 件目", COMPANY, splat),
        ("よその物件", ANOTHER_COMPANY, another),
        ("2 件目", COMPANY, splat),
    ):
        response = client.post(PROPERTIES, json=new_property(file, name=name), headers=company)
        assert response.status_code == 201

    names = [row["name"] for row in client.get(PROPERTIES, headers=COMPANY).json()]
    assert names == ["2 件目", "1 件目"]


def test_property_can_show_several_scans(
    client: TestClient, session: Session, image_dir: Path, splat: FileRef
):
    another = save_sample_scan(session, "another-house", image_dir)
    session.commit()
    scans = [
        {"splat_file_id": splat.id, "label": "家の中", "is_default": False},
        {
            "splat_file_id": splat_of(session, another.scan).id,
            "label": "家の外",
            "is_default": True,
        },
    ]

    response = client.post(PROPERTIES, json=new_property(splat, scans=scans), headers=COMPANY)

    saved = [(row["scan_id"], row["label"], row["is_default"]) for row in response.json()["scans"]]
    assert saved == [(splat.scan_id, "家の中", False), (another.scan.id, "家の外", True)]


def test_price_can_be_undecided(client: TestClient, splat: FileRef):
    response = client.post(PROPERTIES, json=new_property(splat, price_yen=None), headers=COMPANY)

    assert response.json()["price_yen"] is None


@pytest.mark.parametrize(
    "changes",
    [
        {"name": " "},
        {"address": ""},
        {"layout": "　"},
        {"deal_type": "lease"},
        {"price_yen": -1},
        {"price_yen": 10**20},
        {"floor_area_m2": 0},
        {"listed_at": "2027-01-10T10:00:00"},
        # 世界標準時に直すと、Python で扱える年から出る
        {"listed_at": "0001-01-01T00:00:00+09:00"},
        {"listed_at": "9999-12-31T23:59:59-09:00"},
        {"listed_at": "0202-01-10T10:00:00+09:00"},
        {"scans": []},
    ],
)
def test_wrong_input_is_refused(
    client: TestClient, session: Session, splat: FileRef, changes: dict[str, Any]
):
    response = client.post(PROPERTIES, json=new_property(splat, **changes), headers=COMPANY)

    assert response.status_code == 422
    assert session.scalar(select(func.count()).select_from(Property)) == 0


@pytest.mark.parametrize("defaults", [(False, False), (True, True)])
def test_exactly_one_scan_is_shown_first(
    client: TestClient,
    session: Session,
    image_dir: Path,
    splat: FileRef,
    defaults: tuple[bool, bool],
):
    another = save_sample_scan(session, "another-house", image_dir)
    session.commit()
    splats = (splat, splat_of(session, another.scan))
    scans = [
        {"splat_file_id": file.id, "label": "家の中", "is_default": is_default}
        for file, is_default in zip(splats, defaults, strict=True)
    ]

    response = client.post(PROPERTIES, json=new_property(splat, scans=scans), headers=COMPANY)

    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == "最初に見せるスキャンを、1 つだけ選んでください"


def test_same_scan_cannot_be_chosen_twice(client: TestClient, splat: FileRef):
    scans = [
        {"splat_file_id": splat.id, "label": label, "is_default": label == "家の中"}
        for label in ("家の中", "家の外")
    ]

    response = client.post(PROPERTIES, json=new_property(splat, scans=scans), headers=COMPANY)

    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == "同じスキャンを 2 回選べません"


@pytest.mark.parametrize("role", ["photo", None])
def test_only_an_existing_splat_can_be_shown(
    client: TestClient, session: Session, sample: SampleScan, role: str | None
):
    """Splat でないファイルも、無いファイルも、見せるものには選べない。"""
    file = FileRef(id=10**9)
    if role:
        file = session.scalars(select(FileRef).where(FileRef.role == role)).first()

    response = client.post(PROPERTIES, json=new_property(file), headers=COMPANY)

    assert response.status_code == 404
    assert response.json() == {
        "detail": "選んだスキャンが見つかりません。画面を読み込み直してください"
    }


def test_showable_scans_have_a_splat_and_the_first_photo(
    client: TestClient, session: Session, sample: SampleScan, splat: FileRef
):
    # 直した画面は、撮った写真より番号が小さくても、代表の写真にしない
    session.get(Photo, sample.front_photo.id).kind = "restored"
    session.commit()

    response = client.get(SHOWABLE_SCANS, headers=COMPANY)

    assert response.json() == [
        {
            "splat_file_id": splat.id,
            "splat_file_name": "splat",
            "scan_name": "見本の家",
            "photo_id": sample.side_photo.id,
        }
    ]


def test_scan_belongs_to_the_company_that_first_used_it(
    client: TestClient, session: Session, image_dir: Path, splat: FileRef
):
    unowned = splat_of(session, save_sample_scan(session, "another-house", image_dir).scan)
    session.commit()

    def showable(company: dict[str, str]) -> list[int]:
        scans = client.get(SHOWABLE_SCANS, headers=company).json()
        return [scan["splat_file_id"] for scan in scans]

    assert showable(ANOTHER_COMPANY) == [unowned.id, splat.id]
    client.post(PROPERTIES, json=new_property(splat), headers=COMPANY)

    assert showable(COMPANY) == [unowned.id, splat.id]
    assert showable(ANOTHER_COMPANY) == [unowned.id]


def test_scan_of_another_company_cannot_be_used(
    client: TestClient, session: Session, image_dir: Path, splat: FileRef
):
    unowned = splat_of(session, save_sample_scan(session, "another-house", image_dir).scan)
    session.commit()
    client.post(PROPERTIES, json=new_property(splat), headers=COMPANY)
    scans = [
        {"splat_file_id": unowned.id, "label": "家の中", "is_default": True},
        {"splat_file_id": splat.id, "label": "家の外", "is_default": False},
    ]

    response = client.post(
        PROPERTIES, json=new_property(splat, scans=scans), headers=ANOTHER_COMPANY
    )

    assert response.status_code == 404
    assert client.get(PROPERTIES, headers=ANOTHER_COMPANY).json() == []
    # 断られた登録で一緒に選んだスキャンは、だれのものにもならない
    session.expire_all()
    assert session.get_one(Scan, unowned.scan_id).company_id is None


def test_scan_without_a_photo_cannot_be_shown(
    client: TestClient, session: Session, sample: SampleScan, splat: FileRef
):
    """撮った写真が無いと、内見で最初に立つ位置を決められない。"""
    for photo in session.scalars(select(Photo).where(Photo.scan_id == sample.scan.id)):
        photo.kind = "restored"
    session.commit()

    scans = client.get(SHOWABLE_SCANS, headers=COMPANY)
    registration = client.post(PROPERTIES, json=new_property(splat), headers=COMPANY)

    assert scans.json() == []
    assert registration.status_code == 404


@pytest.mark.parametrize(
    ("method", "path"), [("GET", PROPERTIES), ("POST", PROPERTIES), ("GET", SHOWABLE_SCANS)]
)
def test_only_companies_can_use_them(client: TestClient, method: str, path: str):
    assert client.request(method, path).status_code == 401
    assert client.request(method, path, headers=login_as("person-1")).status_code == 403
