from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.scans.stored_files import get_scan_storage
from app.uploads.storage import S3Bucket
from tests.sample_scan import SampleScan

pytestmark = pytest.mark.usefixtures("logged_in", "listed_sample")


def test_photo_has_its_pose_and_cameras(client: TestClient, sample: SampleScan):
    photo = client.get(f"/api/photos/{sample.side_photo.id}").json()

    viewer_camera = photo.pop("viewer_camera")
    assert photo == {
        "id": sample.side_photo.id,
        "scan_id": sample.scan.id,
        "entity_id": sample.side_photo.entity_id,
        "name": "side.jpg",
        "kind": "real",
        "used_for_training": True,
        "frame_index": None,
        "time_s": None,
        "blur": None,
        "colmap_pose": {"qw": 1, "qx": 0, "qy": 0, "qz": 0, "tx": 0, "ty": 0, "tz": -1},
        "camera": {
            "model": "PINHOLE",
            "width": 400,
            "height": 200,
            "fx": 100,
            "fy": 100,
            "cx": 200,
            "cy": 100,
            "params": [100, 100, 200, 100],
        },
    }
    assert viewer_camera["position"] == [1, 0, -2]
    assert viewer_camera["fov_y_deg"] == pytest.approx(90)
    assert viewer_camera["aspect"] == 2


def test_photo_image_is_served(client: TestClient, sample: SampleScan):
    response = client.get(f"/api/photos/{sample.front_photo.id}/image")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert response.content == b"front.jpg"


def test_photo_image_is_not_kept_by_the_browser(client: TestClient, sample: SampleScan):
    """残すと、ログアウトしたあとや、次に使う人にも見える。"""
    response = client.get(f"/api/photos/{sample.front_photo.id}/image")

    assert response.headers["cache-control"] == "no-store"


def test_missing_image_file_is_not_found(client: TestClient, sample: SampleScan, image_dir: Path):
    (image_dir / "front.jpg").unlink()

    response = client.get(f"/api/photos/{sample.front_photo.id}/image")

    assert response.status_code == 404
    assert response.json() == {"detail": "front.jpg が保存先にありません"}


def test_photo_image_in_the_bucket_is_served(
    client: TestClient, sample: SampleScan, bucket: S3Bucket
):
    app.dependency_overrides[get_scan_storage] = lambda: bucket
    path = f"/api/photos/{sample.front_photo.id}/image"
    missing = client.get(path)
    bucket.save("front.jpg", BytesIO(b"in the bucket"), "image/jpeg")

    response = client.get(path)

    assert (missing.status_code, missing.json()) == (
        404,
        {"detail": "front.jpg が保存先にありません"},
    )
    assert (response.status_code, response.content) == (200, b"in the bucket")
    assert response.headers["content-type"] == "image/jpeg"
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("path", ["/api/photos/0", "/api/photos/0/image"])
def test_unknown_photo_is_not_found(client: TestClient, path: str):
    assert client.get(path).status_code == 404
