from pathlib import Path

import pytest
from PIL import Image

from scan_processing.cameras import matching
from scan_processing.cameras.matching import (
    Device,
    choose_pairs,
    find_features,
    guess_camera,
    match_pairs,
    match_photos,
)
from tests.camera_models import PINHOLE

NAMES = [f"{frame:06}.jpg" for frame in range(0, 120, 10)]


def pair_steps(pairs: list[tuple[str, str]]) -> dict[int, list[int]]:
    """何枚先の写真と組にしたかごとの、始めの写真の順番。"""
    steps = {}
    for first, second in pairs:
        start = NAMES.index(first)
        steps.setdefault(NAMES.index(second) - start, []).append(start)
    return steps


def test_pairs_photos_that_are_close_in_time_and_ones_that_may_show_the_same_place() -> None:
    assert pair_steps(choose_pairs(NAMES, nearby=5, revisit_every=3)) == {
        # すぐ近くの全部
        1: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
        2: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
        3: [0, 1, 2, 3, 4, 5, 6, 7, 8],
        4: [0, 1, 2, 3, 4, 5, 6, 7],
        5: [0, 1, 2, 3, 4, 5, 6],
        # 間隔を 2 倍ずつ広げたもの
        8: [0, 1, 2, 3],
        # 3 枚ごとの写真の総当たり
        6: [0, 3],
        9: [0],
    }


def test_a_pair_is_chosen_only_once() -> None:
    pairs = choose_pairs(NAMES, nearby=8, revisit_every=1)
    assert len(pairs) == len(set(pairs)) == 66


def test_the_first_camera_has_no_distortion_and_uses_the_long_side(work_dir: Path) -> None:
    photo = work_dir / "tall.jpg"
    Image.new("L", (60, 100)).save(photo)
    camera = guess_camera(photo, focal_ratio=0.5)
    assert camera.model_name == "OPENCV"
    assert (camera.width, camera.height) == (60, 100)
    assert camera.params.tolist() == [50, 50, 30, 50, 0, 0, 0, 0]


@pytest.mark.parametrize(("device", "use_gpu"), [(Device.GPU, 1), (Device.CPU, 0)])
def test_the_same_device_finds_the_features_and_compares_them(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch, device: Device, use_gpu: int
) -> None:
    given = {}
    monkeypatch.setattr(matching, "run_colmap", lambda *command: given.update(command[-1]))
    database = work_dir / "database.db"
    find_features("colmap", database, work_dir, ["1.jpg"], PINHOLE, device)
    match_pairs("colmap", database, [("1.jpg", "2.jpg")], device)
    assert given["FeatureExtraction.use_gpu"] == use_gpu
    assert given["FeatureMatching.use_gpu"] == use_gpu


@pytest.fixture
def steps(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, bytes | None]]:
    """COLMAP を動かす代わりに、何をしたかと、そのときの database の中身を覚える。"""
    steps = []

    def look(database: Path) -> bytes | None:
        if database.exists():
            return database.read_bytes()
        return None

    def find_features(_colmap: str, database: Path, *_: object) -> None:
        steps.append(("特徴点", look(database)))
        database.write_bytes(b"features")

    def match_pairs(_colmap: str, database: Path, *_: object) -> None:
        steps.append(("対応", look(database)))

    monkeypatch.setattr(matching, "find_features", find_features)
    monkeypatch.setattr(matching, "match_pairs", match_pairs)
    return steps


def match(work_dir: Path) -> None:
    match_photos("colmap", work_dir / "matches.db", Path("photos"), NAMES, None, [], Device.CPU)


def test_features_that_were_cut_off_are_found_from_the_beginning(
    work_dir: Path, steps: list[tuple[str, bytes | None]]
) -> None:
    for name in ("matches.db", "matches.db-wal"):
        (work_dir / name).write_bytes(b"half")
    match(work_dir)
    assert steps == [("特徴点", None), ("対応", b"features")]
    assert not (work_dir / "matches.db-wal").exists()


def test_pairs_are_matched_from_where_it_stopped(
    work_dir: Path, steps: list[tuple[str, bytes | None]]
) -> None:
    match(work_dir)
    (work_dir / "matches.db").write_bytes(b"features and some pairs")
    steps.clear()
    match(work_dir)
    assert steps == [("対応", b"features and some pairs")]
