from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.sample_scan import SampleScan, save_sample_scan

pytestmark = pytest.mark.usefixtures("logged_in_as_company")


def test_scans_are_listed(
    client: TestClient, session: Session, sample: SampleScan, image_dir: Path
):
    other = save_sample_scan(session, "other-house", image_dir)

    scans = client.get("/api/scans").json()

    assert scans == [
        {
            "id": house.scan.id,
            "entity_id": house.scan.entity_id,
            "key": key,
            "room_key": None,
            "name": "見本の家",
            "frame": "viewer",
            "units": "m",
            "created_at": "2026-01-01T00:00:00Z",
        }
        for house, key in ((sample, "sample-house"), (other, "other-house"))
    ]


def test_scan_has_its_transform_and_adopted_values(client: TestClient, sample: SampleScan):
    scan = client.get("/api/scans/sample-house").json()

    assert scan["id"] == sample.scan.id
    assert scan["colmap_to_viewer"] == sample.scan.colmap_to_viewer
    assert list(scan["facts"]) == ["frame.meters_per_unit"]
    assert scan["facts"]["frame.meters_per_unit"]["value"] == 1.0
    assert scan["facts"]["frame.meters_per_unit"]["unit"] == "m"


def test_unknown_scan_is_not_found(client: TestClient):
    for path in ("", "/objects", "/scene-facts"):
        response = client.get(f"/api/scans/unknown{path}")

        assert response.status_code == 404
        assert response.json() == {"detail": "unknown というスキャンはありません"}
