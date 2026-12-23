from pathlib import Path

import numpy as np
import pycolmap
import pytest
from PIL import Image

from scan_pipeline.installed_tools import InstalledTools
from scan_processing.cameras.photo_set import choose_held_out, pick_photos, undistort_photos
from scan_processing.video.selection import ScoredFrame
from tests.camera_models import look_from, make_model

DISTORTED = pycolmap.Camera(
    model="OPENCV", width=320, height=240, params=[200, 200, 160, 120, -0.2, 0, 0, 0]
)
POSES = {
    "000030.jpg": look_from([1, 2, 3], 20),
    "000060.jpg": look_from([4, 5, 6]),
    "000090.jpg": look_from([7, 8, 9]),
}


def write_images(folder: Path, names: list[str]) -> Path:
    folder.mkdir(parents=True)
    for name in names:
        Image.new("L", (DISTORTED.width, DISTORTED.height), 128).save(folder / name)
    return folder


def test_photos_to_score_with_are_sharp_and_spread_out() -> None:
    # 4 枚に 1 枚がぼやけている。くっきりした 45 枚から、8 番目と、そのあと 16 枚おきに選ぶ
    frames = [ScoredFrame(30 * n, 0, n, 0.2 + 0.3 * (n % 4 == 0) + n / 1000) for n in range(60)]
    chosen = choose_held_out(frames)
    assert [frame.frame // 30 for frame in chosen] == [11, 33, 54]


def test_picks_only_the_named_photos(work_dir: Path) -> None:
    source = work_dir / "all"
    write_images(source / "images", list(POSES))
    (source / "sparse" / "0").mkdir(parents=True)
    make_model(POSES).write(source / "sparse" / "0")
    pick_photos(source, {"000030.jpg", "000090.jpg"}, work_dir / "some")

    picked = sorted((work_dir / "some" / "images").iterdir())
    assert [path.name for path in picked] == ["000030.jpg", "000090.jpg"]
    assert all(path.samefile(source / "images" / path.name) for path in picked)
    model = pycolmap.Reconstruction(work_dir / "some" / "sparse" / "0")
    centers = {image.name: image.projection_center().tolist() for image in model.images.values()}
    assert centers == {
        "000030.jpg": pytest.approx([1, 2, 3]),
        "000090.jpg": pytest.approx([7, 8, 9]),
    }


def test_makes_straight_photos_with_the_same_poses(tools: InstalledTools, work_dir: Path) -> None:
    photos = write_images(work_dir / "photos", list(POSES))
    model = make_model(POSES, DISTORTED)
    # 目印の写真は、別のカメラで撮ってある
    model.add_camera_with_trivial_rig(
        pycolmap.Camera(camera_id=2, model="PINHOLE", width=9, height=9, params=[9, 9, 4, 4])
    )
    landmark = pycolmap.Image(name="images/landmark.jpg", camera_id=2, image_id=99)
    model.add_image_with_trivial_frame(landmark, look_from([0, 0, 0]))
    (work_dir / "model").mkdir()
    model.write(work_dir / "model")

    output = work_dir / "set"
    names = ["000030.jpg", "000060.jpg", "000120.jpg"]
    placed = undistort_photos(tools.colmap, work_dir / "model", photos, names, output, 95)

    assert placed == {"000030.jpg", "000060.jpg"}
    assert sorted(path.name for path in output.iterdir()) == ["images", "sparse"]
    assert {path.name for path in (output / "images").iterdir()} == placed
    straight = pycolmap.Reconstruction(output / "sparse" / "0")
    [camera] = straight.cameras.values()
    assert camera.model_name == "PINHOLE"
    with Image.open(output / "images" / "000030.jpg") as photo:
        assert photo.size == (camera.width, camera.height)
    image = straight.find_image_with_name("000030.jpg")
    assert image.projection_center().tolist() == pytest.approx([1, 2, 3])
    assert np.degrees(image.cam_from_world().rotation.angle()) == pytest.approx(20)
    assert len(image.points2D) == 0
    assert straight.num_points3D() == 2
    assert not list(work_dir.glob("tmp*"))
