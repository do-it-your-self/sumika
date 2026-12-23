from pathlib import Path

import numpy as np
import pycolmap
import pytest
from PIL import Image, ImageFilter

from scan_processing.cameras.reference import choose_landmarks, load_reference
from scan_processing.errors import ProcessingError
from tests.camera_models import PINHOLE, look_from, make_model


def write_reference(folder: Path, model: pycolmap.Reconstruction) -> Path:
    (folder / "sparse" / "0").mkdir(parents=True)
    model.write(folder / "sparse" / "0")
    return folder


def write_photos(folder: Path, blurs: dict[str, float]) -> None:
    """blurs は、写真の名前ごとの、ぼかす半径。"""
    pattern = np.random.default_rng(0).integers(0, 256, (120, 160), np.uint8)
    (folder / "images").mkdir()
    for name, radius in blurs.items():
        photo = Image.fromarray(pattern).filter(ImageFilter.GaussianBlur(radius))
        photo.save(folder / "images" / name)


def test_reads_the_poses_in_the_order_of_the_names(work_dir: Path) -> None:
    model = make_model({"b.png": look_from([1, 2, 3], 40), "a.png": look_from([4, 5, 6])})
    reference = load_reference(write_reference(work_dir, model))
    assert list(reference.poses) == ["images/a.png", "images/b.png"]
    pose = reference.poses["images/b.png"]
    assert pose.tgt_origin_in_src().tolist() == pytest.approx([1, 2, 3])
    assert np.degrees(pose.rotation.angle()) == pytest.approx(40)
    assert reference.camera.params.tolist() == PINHOLE.params.tolist()


def test_refuses_a_folder_without_poses(work_dir: Path) -> None:
    with pytest.raises(ProcessingError, match="基準のスキャンの撮影位置が .* にありません"):
        load_reference(work_dir)


def test_refuses_photos_of_more_than_one_camera(work_dir: Path) -> None:
    model = make_model({"a.png": look_from([1, 2, 3])})
    model.add_camera_with_trivial_rig(
        pycolmap.Camera(camera_id=2, model="PINHOLE", width=9, height=9, params=[9, 9, 4, 4])
    )
    with pytest.raises(ProcessingError, match="1 台のカメラで撮った.*2 台分あります"):
        load_reference(write_reference(work_dir, model))


def test_refuses_a_photo_name_that_colmap_cannot_read(work_dir: Path) -> None:
    model = make_model({"a.png": look_from([1, 2, 3]), "b 1.png": look_from([4, 5, 6])})
    with pytest.raises(ProcessingError, match="空白は使えません（b 1.png）"):
        load_reference(write_reference(work_dir, model))


def test_the_sharpest_photo_of_every_few_becomes_a_landmark(work_dir: Path) -> None:
    blurs = {"1.png": 3, "2.png": 1, "3.png": 2, "4.png": 2, "5.png": 3, "6.png": 0, "7.png": 3}
    model = make_model({name: look_from([0, 0, 0]) for name in blurs})
    write_photos(write_reference(work_dir, model), blurs)
    landmarks = choose_landmarks(load_reference(work_dir), every=3)
    assert landmarks == ["images/2.png", "images/6.png", "images/7.png"]
