from pathlib import Path

import numpy as np
import pycolmap
import pytest

from scan_processing.cameras import alignment
from scan_processing.cameras.alignment import (
    SectionCheck,
    count_landmarks,
    find_transform,
    measure_alignment,
    register_landmarks,
)
from scan_processing.cameras.matching import Device
from scan_processing.cameras.reference import ReferenceScan
from scan_processing.errors import ProcessingError
from tests.camera_models import PINHOLE, look_from, make_model

SCALE = 2.5
MOVED = pycolmap.Sim3d(SCALE, pycolmap.Rotation3d(np.array([0.3, -0.5, 0.2])), [4, -2, 7])


def make_reference(count: int) -> ReferenceScan:
    """歩いて撮った、位置の分かっている写真。"""
    centers = np.random.default_rng(1).uniform(-5, 5, (count, 3))
    poses = {f"images/{n:03}.jpg": look_from(center, 9 * n) for n, center in enumerate(centers)}
    return ReferenceScan(Path("unused"), PINHOLE, poses)


def solve(reference: ReferenceScan, errors: np.ndarray) -> pycolmap.Reconstruction:
    """位置が errors（m）だけずれて求まり、大きさと向きが決まっていないモデル。"""
    poses = {}
    for (name, pose), error in zip(reference.poses.items(), errors, strict=True):
        poses[name] = pycolmap.Rigid3d(
            pose.rotation, pose.translation - pose.rotation.matrix() @ error
        )
    model = make_model({"000030.jpg": look_from([0, 0, 0]), **poses})
    model.transform(MOVED.inverse())
    return model


def distances(model: pycolmap.Reconstruction, reference: ReferenceScan) -> np.ndarray:
    return np.array(
        [
            np.linalg.norm(
                model.find_image_with_name(name).projection_center() - pose.tgt_origin_in_src()
            )
            for name, pose in reference.poses.items()
        ]
    )


def test_puts_the_model_in_the_coordinates_of_the_reference() -> None:
    reference = make_reference(12)
    model = solve(reference, np.zeros((12, 3)))
    assert distances(model, reference).min() > 1
    transform = find_transform(model, reference, close_m=0.1)
    assert transform.scale == pytest.approx(SCALE)
    model.transform(transform)
    assert distances(model, reference).max() < 1e-6


def test_photos_put_in_a_wrong_place_do_not_pull_the_others() -> None:
    reference = make_reference(30)
    errors = np.zeros((30, 3))
    errors[4:16] = [3, 1, 0]
    model = solve(reference, errors)
    model.transform(find_transform(model, reference, close_m=0.1))
    far = distances(model, reference) > 0.1
    assert np.flatnonzero(far).tolist() == list(range(4, 16))
    assert distances(model, reference)[~far].max() < 1e-6


def test_uses_every_photo_that_fits_and_not_only_a_few() -> None:
    reference = make_reference(200)
    errors = np.random.default_rng(2).uniform(-0.05, 0.05, (200, 3))
    model = solve(reference, errors)
    model.transform(find_transform(model, reference, close_m=0.1))
    # 全部の写真でずれの合計を最小にすると、もとの正しい座標よりも、ずれは小さくなる
    assert (distances(model, reference) ** 2).sum() < (errors**2).sum()


def test_uses_the_photos_that_fit_in_the_end() -> None:
    reference = make_reference(200)
    errors = np.random.default_rng(4).uniform(-0.1, 0.1, (200, 3))
    model = solve(reference, errors)
    model.transform(find_transform(model, reference, close_m=0.1))
    close = distances(model, reference) <= 0.1
    assert 50 < close.sum() < 150
    # 重なった写真だけでずれを最小にすると、その写真のずれは、向きが打ち消しあって平均が 0 になる
    found = [model.find_image_with_name(name).projection_center() for name in reference.poses]
    known = [pose.tgt_origin_in_src() for pose in reference.poses.values()]
    assert np.subtract(found, known)[close].mean(axis=0) == pytest.approx([0, 0, 0], abs=1e-9)


@pytest.mark.parametrize("count", [9, 10])
def test_needs_enough_landmarks(count: int) -> None:
    reference = make_reference(count)
    model = solve(reference, np.zeros((count, 3)))
    if count == 10:
        find_transform(model, reference, close_m=0.1)
        return
    with pytest.raises(ProcessingError, match="目印の写真は 9 枚しか位置が求まらず"):
        find_transform(model, reference, close_m=0.1)


def test_refuses_when_the_landmarks_do_not_fit_together() -> None:
    reference = make_reference(20)
    errors = np.random.default_rng(3).uniform(-5, 5, (20, 3))
    with pytest.raises(ProcessingError, match="10 枚以上、分かっている位置から 0.1 m 以内に"):
        find_transform(solve(reference, errors), reference, close_m=0.1)


def test_measures_how_far_the_landmarks_are_from_where_they_should_be() -> None:
    reference = ReferenceScan(
        Path("unused"), PINHOLE, {f"images/{n}.jpg": look_from([n, 0, 0], 10) for n in range(6)}
    )
    found = {
        "images/0.jpg": look_from([0.03, 0, 0], 11),
        "images/1.jpg": look_from([1, 0.01, 0], 12),
        "images/2.jpg": look_from([2, 0, 3], 60),
        "images/3.jpg": look_from([3.02, 0, 0], 13),
        "images/4.jpg": look_from([4, 0, 0.2], 14),
        "images/5.jpg": look_from([5, 0.05, 0], 16),
        "000030.jpg": look_from([50, 0, 0], 90),
        "000060.jpg": look_from([60, 0, 0], 90),
    }
    times = {f"{30 * index:06}.jpg": index / 2 for index in range(9)}
    check = measure_alignment(make_model(found), reference, times, landmarks_tried=8, close_m=0.1)
    assert (check.photos, check.photos_placed) == (9, 2)
    assert (check.landmarks_tried, check.landmarks, check.close, check.close_m) == (8, 6, 4, 0.1)
    assert check.position_m_of_close.model_dump() == {"median": 0.025, "p90": 0.044, "max": 0.05}
    assert check.rotation_deg_of_close.model_dump() == {"median": 2.5, "p90": 5.1, "max": 6}
    assert check.position_m.model_dump() == {"median": 0.04, "p90": 1.6, "max": 3}
    assert check.rotation_deg.model_dump() == {"median": 3.5, "p90": 28, "max": 50}
    assert [worst.model_dump() for worst in check.worst] == [
        {"photo": "images/2.jpg", "position_m": 3, "rotation_deg": 50},
        {"photo": "images/4.jpg", "position_m": 0.2, "rotation_deg": 4},
        {"photo": "images/5.jpg", "position_m": 0.05, "rotation_deg": 6},
        {"photo": "images/0.jpg", "position_m": 0.03, "rotation_deg": 1},
        {"photo": "images/3.jpg", "position_m": 0.02, "rotation_deg": 3},
    ]


def test_the_landmarks_are_found_and_compared_on_the_given_device(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    used = []
    for name in ("find_features", "match_pairs"):
        monkeypatch.setattr(alignment, name, lambda *given: used.append(given[-1]))
    monkeypatch.setattr(alignment, "register_photos", lambda *_: None)
    register_landmarks(
        "colmap",
        work_dir / "database.db",
        work_dir / "model",
        make_reference(3),
        [("images/000.jpg", "000030.jpg")],
        work_dir / "output",
        Device.CPU,
    )
    assert used == [Device.CPU, Device.CPU]


def test_measures_how_far_every_part_of_the_walk_is_off() -> None:
    """同じ廊下を 4 回歩く。2 回目は 25 度回り、3 回目は目印が写っておらず、4 回目は 0.3 m 高い。"""
    turned = pycolmap.Sim3d(1, pycolmap.Rotation3d(np.array([0, np.radians(25), 0])), np.zeros(3))
    aside = pycolmap.Sim3d(1, pycolmap.Rotation3d(), np.array([0, 0, 2.7]))
    above = pycolmap.Sim3d(1, pycolmap.Rotation3d(), np.array([0, 0.3, 0]))
    walked = [pycolmap.Sim3d(), turned, aside, above]
    reference = ReferenceScan(
        Path("unused"),
        PINHOLE,
        {f"images/{n:02}.jpg": look_from([0.5 * n, 1, n % 2]) for n in range(12)},
    )
    found, together = {}, []
    for index in range(40):
        pose = look_from([0.2 * (index % 10), 0, 0])
        found[f"{index:06}.jpg"] = walked[index // 10].transform_camera_world(pose)
    times = {name: index / 2 for index, name in enumerate(found)}
    for index, (name, pose) in enumerate(reference.poses.items()):
        number = [0, 1, 3][index // 4]
        found[name] = walked[number].transform_camera_world(pose)
        together.append({name, f"{10 * number + 5:06}.jpg"})

    model = make_model(found, seen_together=together)
    check = measure_alignment(model, reference, times, landmarks_tried=12, close_m=0.1)
    # 25 度回ると、端から 0.9 m の所は 0.9 × 2 × sin(12.5 度) 動く
    unknown = {"in_place": False, "off_m": None, "turn_deg": None}
    assert check.sections == [
        SectionCheck(start_s=0, end_s=4.5, photos=10, in_place=True, off_m=0, turn_deg=0),
        SectionCheck(start_s=5, end_s=9.5, photos=10, in_place=False, off_m=0.3896, turn_deg=25),
        SectionCheck(start_s=10, end_s=14.5, photos=10, **unknown),
        SectionCheck(start_s=15, end_s=19.5, photos=10, in_place=False, off_m=0.3, turn_deg=0),
    ]
    # 近さの基準を緩めても、向きの基準は変わらない
    loose = measure_alignment(model, reference, times, landmarks_tried=12, close_m=0.5)
    assert [section.in_place for section in loose.sections] == [True, False, False, True]


def test_counts_the_photos_that_see_more_landmarks_in_a_wrong_place_than_in_the_right_one() -> None:
    known = {f"images/{n}.jpg": look_from([n, 0, 0]) for n in range(5)}
    # 0・1・2 は正しい場所に、3・4 は間違った場所に置かれている
    found = {name: look_from([n, 0, 0 + 3 * (n >= 3)]) for n, name in enumerate(known)}
    seen = {
        "000000.jpg": [0],
        "000030.jpg": [0, 1, 3],
        "000060.jpg": [0, 3],
        "000090.jpg": [0, 3, 4],
        "000120.jpg": [4],
        "000150.jpg": [1, 2],
        "000180.jpg": [],
    }
    together = [{photo, f"images/{n}.jpg"} for photo, numbers in seen.items() for n in numbers]
    # 同じ目印の点がいくつ写っていても、目印 1 枚として数える
    together += [{"000030.jpg", "images/3.jpg"}] * 5
    found |= {photo: look_from([0.1 * n, 1, 0]) for n, photo in enumerate(seen)}
    times = {photo: n / 2 for n, photo in enumerate(seen)}
    reference = ReferenceScan(Path("unused"), PINHOLE, known)
    model = make_model(found, seen_together=together)
    check = measure_alignment(model, reference, times, landmarks_tried=5, close_m=0.1)
    assert (check.photos_checked, check.photos_doubtful) == (6, 2)


def test_tells_where_the_photos_without_a_place_are() -> None:
    reference = make_reference(3)
    names = [f"{index:06}.jpg" for index in range(10)]
    # 名前の順ではなく、撮った順に見る
    times = {name: 0.3333 * index for index, name in reversed(list(enumerate(names)))}
    placed = {names[index]: look_from([0.1 * index, 0, 0]) for index in (1, 2, 6, 7, 8)}
    model = make_model({**placed, **reference.poses})
    check = measure_alignment(model, reference, times, landmarks_tried=3, close_m=0.1)
    assert (check.photos, check.photos_placed) == (10, 5)
    assert [(place.start_s, place.end_s, place.photos) for place in check.unplaced] == [
        (0, 0, 1),
        (1, 1.67, 3),
        (3, 3, 1),
    ]


def test_counts_only_the_landmarks_of_the_photos_that_were_compared(work_dir: Path) -> None:
    reference = make_reference(5)
    with pycolmap.Database.open(work_dir / "database.db") as database:
        camera = database.write_camera(PINHOLE)
        for name in ("000030.jpg", *list(reference.poses)[:3]):
            database.write_image(pycolmap.Image(name=name, camera_id=camera))
    assert count_landmarks(work_dir / "database.db", reference) == 3
