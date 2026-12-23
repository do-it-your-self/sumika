import hashlib
import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from app.database import Base, engine
from app.facts.models import Fact
from app.facts.validation import InvalidFact
from app.kinds.models import FactKey, RelationKind
from app.kinds.sync import sync_kinds
from app.scan_loading.__main__ import main
from app.scan_loading.load import ScanAlreadyLoaded, load_scan
from app.scans.models import FileRef, Scan, StorageRoot
from tests.sample_artifacts import (
    PHOTOS,
    SCAN_KEY,
    VERSION,
    SampleArtifacts,
    edit_json,
    part_fact,
    write_sample_artifacts,
)
from tests.sample_scan import save

BACKEND_DIR = Path(__file__).parent.parent


@pytest.fixture
def artifacts() -> Iterator[SampleArtifacts]:
    with TemporaryDirectory() as directory:
        yield write_sample_artifacts(Path(directory))


def load(session: Session, artifacts: SampleArtifacts) -> Scan:
    return load_scan(session, artifacts.manifest, artifacts.data_dir)


def count_rows(session: Session) -> dict[str, int]:
    return {
        name: session.scalar(select(func.count()).select_from(table))
        for name, table in Base.metadata.tables.items()
    }


def values(facts: dict[str, dict[str, Any]]) -> dict[str, Any]:
    return {key: fact["value"] for key, fact in facts.items()}


def test_scan_and_its_scene_are_served_by_the_api(
    session: Session, client: TestClient, artifacts: SampleArtifacts
):
    load(session, artifacts)

    scene = client.get(f"/api/scans/{SCAN_KEY}/scene-facts").json()
    assert scene["scan"]["name"] == "見本の家"
    assert values(scene["scan"]["facts"]) == {"frame.meters_per_unit": 1}
    assert [(level["ref"], values(level["facts"])) for level in scene["levels"]] == [
        ("level:1", {"level.height_m": 0})
    ]
    window, door = scene["openings"]
    assert (window["ref"], window["kind"], window["label"]["ja"]) == ("opening:1", "window", "窓")
    assert values(window["facts"]) == {"opening.confirmed": "opening", "opening.width_m": 2}
    assert [
        (relation["kind"], relation["target"]["ref"], values(relation["facts"]))
        for relation in window["relations"]
    ] == [("near", "object:3", {"relation.distance_m": 4}), ("on_level", "level:1", {})]
    assert (door["ref"], door["kind"]) == ("opening:2", "door")
    assert values(door["facts"]) == {"opening.confirmed": "not_opening"}


def test_objects_are_served_with_their_photos(
    session: Session, client: TestClient, artifacts: SampleArtifacts
):
    load(session, artifacts)

    window, door, tree = client.get(f"/api/scans/{SCAN_KEY}/objects").json()
    assert [row["label"]["name"] for row in (window, door, tree)] == ["window", "door", "tree"]
    assert (door["local_id"], door["splat_count"]) == (2, 2)
    assert (door["box_min"], door["box_max"]) == ([2, 0, 0], [3, 1, 1])

    photos = client.get(f"/api/objects/{window['id']}/photos").json()
    assert [(photo["rank"], photo["box_px"]) for photo in photos] == [
        (1, [1, 20, 30, 40]),
        (2, [2, 20, 30, 40]),
    ]
    photo = client.get(f"/api/photos/{photos[0]['photo_id']}").json()
    assert (photo["name"], photo["frame_index"]) == ("000020.jpg", 20)
    assert (photo["time_s"], photo["blur"]) == (1, 0.75)
    assert photo["colmap_pose"] == {"qw": 0, "qx": 1, "qy": 0, "qz": 0, "tx": 1, "ty": 2, "tz": 3}
    assert (photo["camera"]["width"], photo["camera"]["fy"]) == (400, 110)
    image = client.get(f"/api/photos/{photo['id']}/image")
    assert image.content == artifacts.photo("000020.jpg").read_bytes()


def test_thumbnail_is_the_chosen_photo_or_the_one_showing_the_object_best(
    session: Session, client: TestClient, artifacts: SampleArtifacts
):
    load(session, artifacts)

    window, door, tree = client.get(f"/api/scans/{SCAN_KEY}/objects").json()
    names = [
        client.get(f"/api/photos/{row['thumbnail_photo_id']}").json()["name"]
        for row in (window, door)
    ]
    assert names == ["000010.jpg", "000020.jpg"]
    assert tree["thumbnail_photo_id"] is None


def load_widths(session: Session, artifacts: SampleArtifacts, widths: list[dict]) -> list[str]:
    """窓の幅だけを値のファイルに書いて読み込み、入った状態を、書いた順に返す。"""
    with edit_json(artifacts.scene("openings.json")) as part:
        part["facts"] = [
            part_fact("opening:1", "opening.width_m", float(number), unit="m", **width)
            for number, width in enumerate(widths, 1)
        ]
    load(session, artifacts)
    query = select(Fact.status).where(Fact.key == "opening.width_m").order_by(Fact.value)
    return list(session.scalars(query))


@pytest.mark.parametrize("status", ["adopted", "candidate", "rejected", "superseded"])
def test_status_written_in_the_file_is_kept(
    session: Session, artifacts: SampleArtifacts, status: str
):
    assert load_widths(session, artifacts, [{"status": status}]) == [status]


def test_values_without_a_status_follow_the_order_of_sources(
    session: Session, artifacts: SampleArtifacts
):
    widths = [{"source": "human_input"}, {"source": "measured_3dgs"}]

    assert load_widths(session, artifacts, widths) == ["adopted", "candidate"]


@pytest.mark.parametrize("written_first", [True, False])
@pytest.mark.parametrize(
    ("written", "status_of_the_other"),
    [
        # 出どころの順では、測った値のほうが先になる
        ({"source": "ai_estimate", "status": "adopted"}, "candidate"),
        # 同じ道具で測った値どうしは、ふつうは前の値が置き換え済みになる
        ({"source": "measured_3dgs", "status": "candidate"}, "adopted"),
    ],
)
def test_status_written_in_the_file_wins_over_the_adoption_rules(
    session: Session,
    artifacts: SampleArtifacts,
    written: dict[str, str],
    status_of_the_other: str,
    written_first: bool,
):
    widths = [written, {"source": "measured_3dgs"}]
    statuses = [written["status"], status_of_the_other]
    if not written_first:
        widths.reverse()
        statuses.reverse()

    assert load_widths(session, artifacts, widths) == statuses


def test_scan_with_the_same_key_is_not_loaded_again(session: Session, artifacts: SampleArtifacts):
    load(session, artifacts)
    before = count_rows(session)

    with pytest.raises(ScanAlreadyLoaded, match=f"{SCAN_KEY} は読み込み済みです"):
        load(session, artifacts)

    assert count_rows(session) == before


def test_scan_with_a_new_key_is_added(session: Session, artifacts: SampleArtifacts):
    load(session, artifacts)
    with edit_json(artifacts.manifest) as manifest:
        manifest["scan"]["key"] = "another-scan"

    load(session, artifacts)

    assert list(session.scalars(select(Scan.key).order_by(Scan.id))) == [SCAN_KEY, "another-scan"]
    assert session.scalars(select(StorageRoot.name)).all() == ["data"]


def test_files_are_kept_by_their_path_under_the_data_dir(
    session: Session, artifacts: SampleArtifacts
):
    load(session, artifacts)

    root = session.get_one(StorageRoot, "data")
    assert (root.storage, Path(root.location)) == ("local", artifacts.data_dir)
    files = {file.path: file for file in session.scalars(select(FileRef))}
    assert {(path, file.role) for path, file in files.items()} == {
        (f"{VERSION}/splat/sample.sog", "splat"),
        (f"{VERSION}/splat/splat-labels.bin", "splat_labels"),
        (f"{VERSION}/splat/splat-labels-objects.bin", "splat_objects"),
        (f"{VERSION}/splat/splat-labels.json", "splat_labels_meta"),
        (f"{PHOTOS}/images/000010.jpg", "photo"),
        (f"{PHOTOS}/images/000020.jpg", "photo"),
        (f"{PHOTOS}/sparse/0/cameras.bin", "colmap_model"),
        (f"{PHOTOS}/sparse/0/images.bin", "colmap_model"),
        (f"{PHOTOS}/sparse/0/points3D.bin", "colmap_model"),
        (f"{PHOTOS}/frames.csv", "frames_csv"),
    }
    content = artifacts.splat.read_bytes()
    splat = files[f"{VERSION}/splat/sample.sog"]
    assert (splat.bytes, splat.sha256) == (len(content), hashlib.sha256(content).hexdigest())


def test_storage_moved_out_of_this_computer_is_not_moved_back(
    session: Session, artifacts: SampleArtifacts
):
    save(session, StorageRoot(name="data", storage="s3", location="s3://sample"))

    load(session, artifacts)

    root = session.get_one(StorageRoot, "data")
    assert (root.storage, root.location) == ("s3", "s3://sample")


def test_storage_in_another_folder_is_refused(session: Session, artifacts: SampleArtifacts):
    save(session, StorageRoot(name="data", storage="local", location="/another/data"))

    with pytest.raises(ValueError, match="/another/data を指しています"):
        load(session, artifacts)


def test_labels_made_for_another_splat_are_refused(session: Session, artifacts: SampleArtifacts):
    artifacts.splat.write_bytes(b"another splat")

    with pytest.raises(ValueError, match="に付けたラベルではありません"):
        load(session, artifacts)


def test_missing_photo_is_refused(session: Session, artifacts: SampleArtifacts):
    artifacts.photo("000020.jpg").unlink()

    with pytest.raises(FileNotFoundError):
        load(session, artifacts)


@pytest.mark.parametrize(
    "location",
    [
        {"root": "work", "path": f"{VERSION}/splat/sample.sog"},
        {"root": "data", "path": "D:/work/sample.sog"},
    ],
)
def test_file_outside_the_data_dir_is_refused(
    session: Session, artifacts: SampleArtifacts, location: dict[str, str]
):
    with edit_json(artifacts.manifest) as manifest:
        manifest["files"]["web_splat"] = location

    with pytest.raises(ValidationError, match="web_splat"):
        load(session, artifacts)


def test_value_that_does_not_fit_its_kind_is_refused(session: Session, artifacts: SampleArtifacts):
    with edit_json(artifacts.scene("openings.json")) as part:
        part["facts"] = [part_fact("opening:1", "opening.width_m", 2.0, unit="cm")]

    with pytest.raises(InvalidFact, match="opening.width_m の unit は"):
        load(session, artifacts)


def test_value_of_something_not_in_the_scan_is_refused(
    session: Session, artifacts: SampleArtifacts
):
    with edit_json(artifacts.scene("openings.json")) as part:
        part["facts"] = [part_fact("opening:9", "opening.width_m", 2.0, unit="m")]

    with pytest.raises(ValueError, match="opening:9 は、このスキャンにありません"):
        load(session, artifacts)


@pytest.fixture
def new_database() -> Iterator[None]:
    """API をまだ一度も起動していない、種類の一覧も空の DB。コマンドは実際に書き込む。"""
    with Session(engine) as session, session.begin():
        session.execute(delete(FactKey))
        session.execute(delete(RelationKind))
    yield
    with Session(engine) as session, session.begin():
        session.execute(text("TRUNCATE entities, storage_roots CASCADE"))
        sync_kinds(session)


def command_line(artifacts: SampleArtifacts) -> list[str]:
    return ["app.scan_loading", str(artifacts.manifest), "--data-dir", str(artifacts.data_dir)]


@pytest.mark.usefixtures("new_database")
def test_command_loads_a_scan_only_once(
    artifacts: SampleArtifacts, monkeypatch: pytest.MonkeyPatch
):
    """1 回目は別のプロセスで動かし、要るモジュールをコマンドが自分で読み込むことも確かめる。"""
    database_url = engine.url.render_as_string(hide_password=False)
    first = subprocess.run(
        [sys.executable, "-m", *command_line(artifacts)],
        cwd=BACKEND_DIR,
        env=os.environ | {"DATABASE_URL": database_url, "PYTHONUTF8": "1"},
        capture_output=True,
        encoding="utf-8",
    )
    assert (first.returncode, first.stdout) == (0, f"{SCAN_KEY} を読み込みました\n"), first.stderr

    monkeypatch.setattr(sys, "argv", command_line(artifacts))
    with pytest.raises(SystemExit, match=f"{SCAN_KEY} は読み込み済みです"):
        main()

    with Session(engine) as session:
        assert session.scalars(select(Scan.key)).all() == [SCAN_KEY]


@pytest.mark.usefixtures("new_database")
def test_command_that_fails_leaves_nothing(
    artifacts: SampleArtifacts, monkeypatch: pytest.MonkeyPatch
):
    with edit_json(artifacts.scene("judgements.json")) as part:
        part["facts"].append(part_fact("opening:1", "opening.width_m", "広い", unit="m"))

    monkeypatch.setattr(sys, "argv", command_line(artifacts))
    with pytest.raises(InvalidFact):
        main()

    with Session(engine) as session:
        assert set(count_rows(session).values()) == {0}
