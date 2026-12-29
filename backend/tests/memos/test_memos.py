"""内見の途中で、メモを残し、見返し、消す。"""

import json
from base64 import b64encode
from pathlib import Path
from typing import Any, BinaryIO

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.main import app
from app.properties.models import Property
from app.uploads.storage import LocalFolder, get_upload_storage
from tests.cognito_tokens import login_as
from tests.sample_property import UNPUBLISHED, property_scan, save_property
from tests.sample_scan import SampleScan

pytestmark = pytest.mark.usefixtures("cognito_keys", "uploads")

WRITER = login_as("person-1")
SOMEONE_ELSE = login_as("person-2")
OWNER = login_as("company-1", groups=["company"])
JPEG = b"\xff\xd8\xff..."
ORIGINAL = b"\xff\xd8\xfforiginal"
EDITED = b"\xff\xd8\xffedited"
PICTURES = {
    "original_picture": b64encode(ORIGINAL).decode(),
    "edited_picture": b64encode(EDITED).decode(),
}
ON_THE_WINDOW = [1.5, 0.5, 1.0]
PICTURE = b"\xff\xd8\xff picture"
IMAGE_ID = "0b6f7c1e-9d2a-4c59-a3b7-5e1f8a2d4c90"
PLACE = {"id": IMAGE_ID, "x": 0.1, "y": 0.2, "width": 0.8, "ratio": 0.75}
PASTED = {**PLACE, "data": b64encode(PICTURE).decode()}
MEMO = {
    "strokes": [[[-0.1, 0.0], [0.1, 0.05]], [[0.0, 0.2]]],
    "text": "## 窓\n- [ ] 網戸を確かめる",
    "note_strokes": [{"points": [[0.1, 0.2], [0.3, 0.4]], "color": "red", "width": "thick"}],
    "anchor": ON_THE_WINDOW,
    "viewpoint": {"x": 1.0, "y": 1.5, "z": 3.0, "yaw": 0.5, "pitch": -0.1},
}


@pytest.fixture
def shown(session: Session, sample: SampleScan, owner: Company) -> Property:
    return save_property(session, owner, [property_scan(session, sample.scan)])


@pytest.fixture
def memos(shown: Property) -> str:
    return f"/api/properties/{shown.id}/memos"


def write(client: TestClient, memos: str, headers: dict[str, str], **changes: Any) -> Any:
    content = {**MEMO, "splats": [[0, 0.6]], "thumbnail": b64encode(JPEG).decode(), **changes}
    return client.post(memos, json=content, headers=headers)


def saved_files(folder: Path) -> list[bytes]:
    return [path.read_bytes() for path in folder.rglob("*") if path.is_file()]


@pytest.mark.parametrize("writer", [WRITER, OWNER])
def test_written_memo_can_be_read_again(client: TestClient, memos: str, writer: dict[str, str]):
    response = write(client, memos, writer)

    assert response.status_code == 201
    memo = response.json()
    assert {name: memo[name] for name in MEMO} == MEMO
    assert memo["object"]["label"]["ja"] == "窓"
    assert memo["has_edited_picture"] is False
    assert client.get(memos, headers=writer).json() == [memo]
    thumbnail = client.get(f"/api/memos/{memo['id']}/thumbnail", headers=writer)
    assert (thumbnail.content, thumbnail.headers["content-type"]) == (JPEG, "image/jpeg")
    assert thumbnail.headers["cache-control"] == "no-store"


@pytest.mark.parametrize(
    "missing",
    [{"strokes": []}, {"text": " \n", "note_strokes": []}],
    ids=["囲みが無い", "ノートが空"],
)
def test_memo_needs_a_circle_and_something_written(
    client: TestClient, memos: str, missing: dict[str, Any]
):
    response = write(client, memos, WRITER, **missing)

    assert response.status_code == 422
    assert client.get(memos, headers=WRITER).json() == []


def test_memo_can_be_written_where_no_object_is(client: TestClient, memos: str):
    memo = write(client, memos, WRITER, splats=[[3, 0.6]]).json()

    assert memo["object"] is None


def test_memo_on_the_glass_belongs_to_the_window(client: TestClient, memos: str):
    """窓の外の景色が見えていても、窓に書いたものとして、窓に札を立てる。"""
    memo = write(
        client,
        memos,
        WRITER,
        anchor=[1.5, 0.5, -30.0],
        viewpoint={"x": 1.5, "y": 0.5, "z": 3.0, "yaw": 0.0, "pitch": 0.0},
    ).json()

    assert memo["object"]["label"]["ja"] == "窓"
    assert memo["anchor"] == pytest.approx([1.5, 0.5, 0.5])


def test_memo_belongs_to_the_object_that_hid_the_ray(
    client: TestClient, sample: SampleScan, memos: str
):
    """札を立てる点が窓の箱の中でも、光線が木に当たっていれば、木のメモにする。"""
    memo = write(client, memos, WRITER, splats=[[0, 0.1], [2, 0.6]]).json()

    assert memo["object"]["id"] == sample.tree.id
    assert memo["anchor"] == ON_THE_WINDOW


def test_memo_of_a_circle_belongs_to_the_circled_object(
    client: TestClient, sample: SampleScan, memos: str
):
    memo = write(client, memos, WRITER, splats=[[2, 0.6]], object_id=sample.door.id).json()

    assert memo["object"]["id"] == sample.door.id
    assert write(client, memos, WRITER, object_id=0).status_code == 404


def test_memo_is_only_for_its_writer(client: TestClient, memos: str, uploads: Path):
    memo = write(client, memos, WRITER).json()

    for other in (SOMEONE_ELSE, OWNER):
        assert client.get(memos, headers=other).json() == []
        thumbnail = client.get(f"/api/memos/{memo['id']}/thumbnail", headers=other)
        assert thumbnail.status_code == 404
        assert client.delete(f"/api/memos/{memo['id']}", headers=other).status_code == 404
        rewritten = client.put(
            f"/api/memos/{memo['id']}/note",
            json={"text": "他の人の文", "note_strokes": []},
            headers=other,
        )
        assert rewritten.status_code == 404
    assert client.get(memos, headers=WRITER).json() == [memo]
    assert saved_files(uploads) == [JPEG]


def test_note_of_a_memo_can_be_rewritten(client: TestClient, memos: str):
    memo = write(client, memos, WRITER).json()
    note = {
        "text": "書き直した文",
        "note_strokes": [{"points": [[0.5, 0.5]], "color": "black", "width": "thin"}],
    }

    response = client.put(f"/api/memos/{memo['id']}/note", json=note, headers=WRITER)

    assert response.status_code == 200
    assert response.json() == {**memo, **note}
    assert client.get(memos, headers=WRITER).json() == [{**memo, **note}]


def test_note_of_a_memo_cannot_be_rewritten_to_nothing(client: TestClient, memos: str):
    memo = write(client, memos, WRITER).json()

    response = client.put(
        f"/api/memos/{memo['id']}/note",
        json={"text": " ", "note_strokes": []},
        headers=WRITER,
    )

    assert response.status_code == 422
    assert client.get(memos, headers=WRITER).json() == [memo]


def test_memo_is_hidden_while_the_property_is_not_listed(
    client: TestClient, session: Session, shown: Property, memos: str
):
    memo = write(client, memos, WRITER).json()
    shown.published = UNPUBLISHED["published"]
    session.commit()

    assert client.get(memos, headers=WRITER).status_code == 404
    assert write(client, memos, WRITER).status_code == 404
    thumbnail = client.get(f"/api/memos/{memo['id']}/thumbnail", headers=WRITER)
    assert thumbnail.status_code == 404
    assert client.delete(f"/api/memos/{memo['id']}", headers=WRITER).status_code == 404

    shown.published = True
    session.commit()
    assert client.get(memos, headers=WRITER).json() == [memo]


def test_own_memos_of_all_properties_are_listed_newest_first(
    client: TestClient, session: Session, sample: SampleScan, owner: Company, shown: Property
):
    another = save_property(session, owner, [property_scan(session, sample.scan)], name="別の家")
    first, second = (
        write(client, f"/api/properties/{chosen.id}/memos", WRITER).json()
        for chosen in (shown, another)
    )
    write(client, f"/api/properties/{shown.id}/memos", SOMEONE_ELSE)

    assert client.get("/api/memos", headers=WRITER).json() == [
        {
            "id": memo["id"],
            "property_id": chosen.id,
            "property_name": chosen.name,
            "created_at": memo["created_at"],
            "scene": {
                "object": memo["object"],
                "text": MEMO["text"],
                "note_strokes": MEMO["note_strokes"],
                "has_edited_picture": False,
                "images": [],
                "viewpoint": MEMO["viewpoint"],
            },
        }
        for memo, chosen in ((second, another), (first, shown))
    ]


def test_only_the_name_and_date_are_listed_while_the_property_is_hidden(
    client: TestClient, session: Session, shown: Property, memos: str
):
    memo = write(client, memos, WRITER).json()
    shown.published = UNPUBLISHED["published"]
    session.commit()

    assert client.get("/api/memos", headers=WRITER).json() == [
        {
            "id": memo["id"],
            "property_id": shown.id,
            "property_name": shown.name,
            "created_at": memo["created_at"],
            "scene": None,
        }
    ]


def test_viewpoint_is_not_listed_after_the_house_is_replaced(
    client: TestClient, session: Session, sample: SampleScan, shown: Property, memos: str
):
    memo = write(client, memos, WRITER).json()
    shown.scans[0].is_default = False
    shown.scans.append(property_scan(session, sample.scan))
    session.commit()

    [listed] = client.get("/api/memos", headers=WRITER).json()
    assert listed["scene"] == {
        "object": memo["object"],
        "text": MEMO["text"],
        "note_strokes": MEMO["note_strokes"],
        "has_edited_picture": False,
        "images": [],
        "viewpoint": None,
    }
    thumbnail = client.get(f"/api/memos/{memo['id']}/thumbnail", headers=WRITER)
    assert thumbnail.content == JPEG


def test_deleted_memo_leaves_nothing(client: TestClient, memos: str, uploads: Path):
    memo = write(client, memos, WRITER).json()

    assert client.delete(f"/api/memos/{memo['id']}", headers=WRITER).status_code == 204

    assert client.get(memos, headers=WRITER).json() == []
    assert saved_files(uploads) == []


def test_memo_of_an_edited_picture_keeps_both_pictures(
    client: TestClient, session: Session, shown: Property, memos: str, uploads: Path
):
    memo = write(client, memos, WRITER, **PICTURES).json()
    pictures = f"/api/memos/{memo['id']}/pictures"

    assert memo["has_edited_picture"] is True
    [listed] = client.get("/api/memos", headers=WRITER).json()
    assert listed["scene"]["has_edited_picture"] is True
    folder = uploads / "documents" / str(shown.id) / "memos"
    assert sorted(path.read_bytes() for path in folder.iterdir()) == sorted(
        [JPEG, ORIGINAL, EDITED]
    )
    for version, content in (("original", ORIGINAL), ("edited", EDITED)):
        picture = client.get(f"{pictures}/{version}", headers=WRITER)
        assert (picture.content, picture.headers["content-type"]) == (content, "image/jpeg")
        assert picture.headers["cache-control"] == "no-store"
        for other in (SOMEONE_ELSE, OWNER):
            assert client.get(f"{pictures}/{version}", headers=other).status_code == 404
        assert client.get(f"{pictures}/{version}").status_code == 401

    assert client.delete(f"/api/memos/{memo['id']}", headers=WRITER).status_code == 204
    assert saved_files(uploads) == []


def test_memo_without_an_edited_picture_has_no_pictures(client: TestClient, memos: str):
    memo = write(client, memos, WRITER).json()

    response = client.get(f"/api/memos/{memo['id']}/pictures/edited", headers=WRITER)
    assert response.status_code == 404


def test_pictures_are_not_left_when_saving_fails(
    client: TestClient, memos: str, uploads: Path, monkeypatch: pytest.MonkeyPatch
):
    save = LocalFolder.save

    def fail_on_the_edited(storage: LocalFolder, path: str, content: BinaryIO, kind: str) -> None:
        save(storage, path, content, kind)
        if (uploads / path).read_bytes() == EDITED:
            raise OSError("置けない")

    monkeypatch.setattr(LocalFolder, "save", fail_on_the_edited)
    with pytest.raises(OSError):
        write(client, memos, WRITER, **PICTURES)

    assert client.get(memos, headers=WRITER).json() == []
    assert saved_files(uploads) == []


def test_thumbnail_in_another_storage_is_kept(
    client: TestClient, memos: str, uploads: Path, image_dir: Path
):
    memo = write(client, memos, WRITER).json()
    app.dependency_overrides[get_upload_storage] = lambda: LocalFolder(image_dir / "another")

    thumbnail = client.get(f"/api/memos/{memo['id']}/thumbnail", headers=WRITER)
    assert thumbnail.status_code == 404
    assert client.delete(f"/api/memos/{memo['id']}", headers=WRITER).status_code == 204
    assert saved_files(uploads) == [JPEG]


@pytest.mark.parametrize(
    ("changes", "status"),
    [
        ({"strokes": [], "text": " \n", "note_strokes": []}, 422),
        ({"text": "あ" * 10_001}, 422),
        ({"note_strokes": [{"points": [], "color": "black", "width": "thin"}]}, 422),
        ({"note_strokes": [{"points": [[0, 0]], "color": "pink", "width": "thin"}]}, 422),
        ({"images": [PLACE]}, 422),
        ({"images": [{**PASTED, "data": b64encode(b"%PDF-1.7").decode()}]}, 415),
        ({"images": [PASTED] * 6}, 422),
        ({"strokes": [[]]}, 422),
        ({"anchor": [0.0, 0.0]}, 422),
        ({"thumbnail": "これは画像ではない"}, 415),
        ({"thumbnail": b64encode(b"%PDF-1.7").decode()}, 415),
        ({"thumbnail": "A" * 13_000_000}, 413),
        ({"original_picture": PICTURES["original_picture"]}, 422),
        ({"edited_picture": PICTURES["edited_picture"]}, 422),
        ({**PICTURES, "edited_picture": b64encode(b"%PDF-1.7").decode()}, 415),
        ({**PICTURES, "original_picture": b64encode(JPEG + b"." * 4_000_000).decode()}, 413),
    ],
)
def test_broken_memo_is_refused(
    client: TestClient, memos: str, uploads: Path, changes: dict[str, Any], status: int
):
    assert write(client, memos, WRITER, **changes).status_code == status

    assert client.get(memos, headers=WRITER).json() == []
    assert saved_files(uploads) == []


def test_viewpoint_must_be_finite(client: TestClient, memos: str, uploads: Path):
    # JSON の仕様に無い NaN も、Python のパーサーは読める
    viewpoint = {**MEMO["viewpoint"], "yaw": float("nan")}
    content = json.dumps({**MEMO, "viewpoint": viewpoint, "thumbnail": b64encode(JPEG).decode()})

    assert client.post(memos, content=content, headers=WRITER).status_code == 422
    assert saved_files(uploads) == []


def image_of(client: TestClient, memo: dict[str, Any], headers: dict[str, str]) -> Any:
    return client.get(f"/api/memos/{memo['id']}/images/{IMAGE_ID}", headers=headers)


def rewrite(client: TestClient, memo: dict[str, Any], **note: Any) -> Any:
    content = {"text": "", "note_strokes": [], **note}
    return client.put(f"/api/memos/{memo['id']}/note", json=content, headers=WRITER)


def test_memo_can_hold_only_a_pasted_image(client: TestClient, memos: str, uploads: Path):
    response = write(client, memos, WRITER, text="", note_strokes=[], images=[PASTED])

    assert response.status_code == 201
    memo = response.json()
    # 中身と保存先のパスは、返さない
    assert memo["images"] == [PLACE]
    assert client.get(memos, headers=WRITER).json() == [memo]
    image = image_of(client, memo, WRITER)
    assert (image.content, image.headers["content-type"]) == (PICTURE, "image/jpeg")
    assert image_of(client, memo, SOMEONE_ELSE).status_code == 404
    assert sorted(saved_files(uploads)) == sorted([JPEG, PICTURE])


def test_pasted_image_can_be_moved_without_sending_it_again(client: TestClient, memos: str):
    memo = write(client, memos, WRITER, images=[PASTED]).json()
    moved = {**PLACE, "x": 0.4, "width": 0.5}

    response = rewrite(client, memo, images=[moved])

    assert response.json()["images"] == [moved]
    assert image_of(client, memo, WRITER).content == PICTURE


def test_removed_image_leaves_no_file(client: TestClient, memos: str, uploads: Path):
    memo = write(client, memos, WRITER, images=[PASTED]).json()

    assert rewrite(client, memo, text="画像は外した").status_code == 200

    assert image_of(client, memo, WRITER).status_code == 404
    assert saved_files(uploads) == [JPEG]


def test_image_without_its_content_is_refused(client: TestClient, memos: str, uploads: Path):
    memo = write(client, memos, WRITER).json()

    assert rewrite(client, memo, images=[PLACE]).status_code == 422

    assert client.get(memos, headers=WRITER).json() == [memo]
    assert saved_files(uploads) == [JPEG]


def test_deleted_memo_leaves_no_image(client: TestClient, memos: str, uploads: Path):
    memo = write(client, memos, WRITER, images=[PASTED]).json()

    assert client.delete(f"/api/memos/{memo['id']}", headers=WRITER).status_code == 204

    assert saved_files(uploads) == []
