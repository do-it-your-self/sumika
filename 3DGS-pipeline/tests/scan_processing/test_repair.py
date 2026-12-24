from pathlib import Path
from typing import Any

import numpy as np
import pycolmap
import pytest

from scan_processing.cameras import colmap, repair
from scan_processing.cameras.repair import move_photos, solve_again
from tests.camera_models import look_from, make_model

MOVE = pycolmap.Sim3d(1.5, pycolmap.Rotation3d(np.array([0.1, 0.5, 0])), np.array([4, 0.5, -2]))
VIDEO = [f"{index}.jpg" for index in range(20)]


def test_a_moved_photo_sees_the_moved_place() -> None:
    model = make_model({"a.jpg": look_from([1, 2, 3], 40), "b.jpg": look_from([4, 5, 6], 50)})
    place = np.array([1, 2, 9.0])
    seen = {image.name: image.cam_from_world() * place for image in model.images.values()}
    move_photos(model, {"a.jpg": MOVE})
    a, b = (model.find_image_with_name(name) for name in ("a.jpg", "b.jpg"))
    assert a.projection_center() == pytest.approx(MOVE * np.array([1, 2, 3.0]))
    assert a.cam_from_world() * (MOVE * place) == pytest.approx(1.5 * seen["a.jpg"])
    assert b.cam_from_world() * place == pytest.approx(seen["b.jpg"])


def test_solves_the_positions_again_and_adds_the_landmarks(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """3.jpg は動かす前に捨てた写真、7.jpg は合わせ直しても点がほとんど見えない写真。"""
    given = {}

    def run_colmap(_colmap: str, command: str, options: dict[str, Any]) -> None:
        given[command] = pycolmap.Reconstruction(options["input_path"])
        poses = {name: look_from([0.1 * index, 0, 0]) for index, name in enumerate(VIDEO)}
        if command == "bundle_adjuster":
            del poses["3.jpg"]
            seen = {**dict.fromkeys(poses, 50), "7.jpg": 49}
            make_model(poses, points_seen=seen).write(options["output_path"])
        if command == "image_registrator":
            poses["images/1.png"] = look_from([0, 1, 0])
            make_model(poses).write(options["output_path"])

    monkeypatch.setattr(repair, "run_colmap", run_colmap)
    monkeypatch.setattr(colmap, "run_colmap", run_colmap)
    kept = [name for name in VIDEO if name != "3.jpg"]
    placed = solve_again(
        "colmap",
        Path("database.db"),
        Path("photos"),
        make_model({name: look_from([0, 0, 0]) for name in kept}),
        {name: 0.5 * index for index, name in enumerate(VIDEO)},
        work_dir / "model",
        min_points=50,
        max_jump=10,
    )
    assert list(given) == ["point_triangulator", "bundle_adjuster", "image_registrator"]
    # 動かす前の点は使わずに、作り直す
    assert given["point_triangulator"].num_points3D() == 0
    assert {image.name for image in given["point_triangulator"].images.values()} == {*kept}
    trusted = {*kept} - {"7.jpg"}
    assert {image.name for image in given["image_registrator"].images.values()} == trusted
    names = {placed.image(image_id).name for image_id in placed.reg_image_ids()}
    assert names == {*trusted, "images/1.png"}
