from pathlib import Path
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.scans.stored_files import get_scan_storage
from app.uploads.storage import S3Bucket
from tests.sample_scan import SampleScan, save_sample_scan

pytestmark = pytest.mark.usefixtures("logged_in", "listed_sample")


def test_objects_of_the_scan_are_listed(
    client: TestClient, session: Session, sample: SampleScan, image_dir: Path
):
    save_sample_scan(session, "other-house", image_dir)

    objects = client.get("/api/scans/sample-house/objects").json()

    assert [row["id"] for row in objects] == [sample.window.id, sample.door.id, sample.tree.id]
    assert objects[0] == {
        "id": sample.window.id,
        "entity_id": sample.window.entity_id,
        "local_id": 1,
        "label": {"label_id": 1, "name": "window", "ja": "窓", "kind": "object"},
        "splat_count": 10,
        "box_min": [1, 0, 0],
        "box_max": [2, 1, 1],
        "thumbnail_photo_id": sample.side_photo.id,
        "opening": {
            "id": sample.window_opening.id,
            "entity_id": sample.window_opening.entity_id,
            "kind": "window",
        },
    }
    assert objects[2]["opening"] is None


def test_objects_can_be_filtered_by_label(client: TestClient, sample: SampleScan):
    def ids_of(label: str) -> list[int]:
        objects = client.get("/api/scans/sample-house/objects", params={"label": label}).json()
        return [row["id"] for row in objects]

    assert ids_of("door") == [sample.door.id]
    assert ids_of("sofa") == []


def test_object_has_adopted_values_and_the_camera_of_its_thumbnail(
    client: TestClient, sample: SampleScan
):
    window = client.get(f"/api/objects/{sample.window.id}").json()

    assert window["facts"]["object.thumbnail_photo"]["value"] == "side.jpg"
    assert window["opening"]["id"] == sample.window_opening.id
    assert window["opening"]["facts"]["opening.width_m"]["value"] == 2.0
    assert window["thumbnail"] == {
        "photo_id": sample.side_photo.id,
        "box_px": [50, 60, 70, 80],
        "viewer_camera": client.get(f"/api/photos/{sample.side_photo.id}").json()["viewer_camera"],
    }


def test_object_without_photos_or_an_opening(client: TestClient, sample: SampleScan):
    tree = client.get(f"/api/objects/{sample.tree.id}").json()

    assert tree["facts"] == {}
    assert tree["opening"] is None
    assert tree["thumbnail"] is None
    assert client.get(f"/api/objects/{sample.tree.id}/photos").json() == []


def test_object_photos_are_in_rank_order(client: TestClient, sample: SampleScan):
    photos = client.get(f"/api/objects/{sample.window.id}/photos").json()

    assert [(row["rank"], row["photo_id"]) for row in photos] == [
        (1, sample.side_photo.id),
        (2, sample.front_photo.id),
    ]
    assert photos[0]["box_px"] == [50, 60, 70, 80]
    assert photos[0]["visible_splats"] == 10
    assert photos[0]["agreeing_splats"] == 9
    assert photos[0]["in_frame"] is True
    assert photos[0]["viewer_camera"]["position"] == [1, 0, -2]
    assert photos[1]["viewer_camera"]["position"] == [1, 0, 0]


@pytest.mark.parametrize("path", ["/api/objects/0", "/api/objects/0/photos"])
def test_unknown_object_is_not_found(client: TestClient, path: str):
    assert client.get(path).status_code == 404


def test_splats_of_the_object_are_listed(client: TestClient, sample: SampleScan, image_dir: Path):
    # 粒ごとの物の番号。512 番の粒の後ろに 0 番の粒が並ぶと、またがった所が 2 番と同じバイトになる
    numbers = [2, 512, 0, 258, 2, 2]
    (image_dir / "splat_objects").write_bytes(b"".join(n.to_bytes(2, "little") for n in numbers))

    splats = client.get(f"/api/objects/{sample.door.id}/splats")

    assert splats.json() == [0, 4, 5]


def test_splat_numbers_are_read_from_the_bucket_by_the_browser(
    client: TestClient, sample: SampleScan, bucket: S3Bucket
):
    path = f"/api/objects/{sample.door.id}/splat-numbers-location"
    assert client.get(path).json() == {"url": None, "object_number": 2}

    app.dependency_overrides[get_scan_storage] = lambda: bucket
    location = client.get(path).json()

    assert location["object_number"] == 2
    assert urlsplit(location["url"]).path.endswith("/splat_objects")


IN_FRONT = {"seen_from": [3.5, 0.5, 5.0], "surface": [3.5, 0.5, 1.0]}


@pytest.mark.parametrize(
    ("splats", "name"),
    [
        ([[1, 0.2], [2, 0.4]], "木"),
        # 1 粒ずつは少なくても、合わせると一番多い
        ([[2, 0.3], [1, 0.2], [1, 0.2]], "ドア"),
        # 壁の手前に、物の粒が薄く重なっている
        ([[2, 0.1], [3, 0.5]], None),
        # 何の粒か分からないものは、数えない
        ([[4, 0.5], [2, 0.1]], "木"),
        ([[4, 0.6]], None),
        ([[999, 0.6]], None),
        ([], None),
    ],
)
def test_pointed_object_is_the_one_that_hid_the_ray_most(
    client: TestClient, splats: list[list[float]], name: str | None
):
    response = client.post(
        "/api/scans/sample-house/pointed-object", json={**IN_FRONT, "splats": splats}
    )

    assert response.status_code == 200
    found = response.json()
    assert (found and found["label"]["ja"]) == name


def test_window_is_pointed_at_when_the_ray_goes_through_it(client: TestClient):
    place = {"seen_from": [1.5, 0.5, 3.0], "surface": [1.5, 0.5, -30.0], "splats": [[2, 0.6]]}

    found = client.post("/api/scans/sample-house/pointed-object", json=place).json()

    assert found["label"]["ja"] == "窓"
