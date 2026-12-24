from collections.abc import Iterable
from pathlib import Path

import numpy as np
import pycolmap
import pytest
from PIL import Image

from scan_pipeline.installed_tools import InstalledTools
from scan_processing.cameras import photo_set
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


def make_frames(blurs: Iterable[float]) -> list[ScoredFrame]:
    return [ScoredFrame(30 * number, 0, number, blur) for number, blur in enumerate(blurs)]


def names_of(frames: Iterable[ScoredFrame]) -> set[str]:
    return {frame.photo_name for frame in frames}


def test_the_sharpest_photo_of_every_twenty_is_used_to_score() -> None:
    sharp = {12: 0.1, 19: 0.15, 25: 0.3, 40: 0.2}
    frames = make_frames(sharp.get(number, 0.5) for number in range(45))
    chosen = choose_held_out(frames, names_of(frames))
    assert [frame.frame // 30 for frame in chosen] == [12, 25, 40]


def test_a_photo_without_a_position_changes_only_the_choice_around_it() -> None:
    frames = make_frames(np.random.default_rng(0).permutation(100) / 100)
    chosen = choose_held_out(frames, names_of(frames))
    not_chosen = [frame for frame in frames[20:40] if frame not in chosen]
    placed = names_of(frames) - {not_chosen[0].photo_name, chosen[3].photo_name}
    again = choose_held_out(frames, placed)
    changed = [before != after for before, after in zip(chosen, again, strict=True)]
    assert changed == [False, False, False, True, False]
    assert names_of(again) <= placed


def test_no_photo_is_used_to_score_where_no_position_was_found() -> None:
    frames = make_frames([0.5] * 60)
    chosen = choose_held_out(frames, names_of([*frames[:20], *frames[40:]]))
    assert chosen == [frames[0], frames[40]]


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


def test_what_is_left_after_a_cut_off_run_is_in_the_output(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (work_dir / "model").mkdir()
    make_model(POSES).write(work_dir / "model")
    made = set()

    def run_colmap(*_: object) -> None:
        made.update(path.name for path in work_dir.iterdir())
        raise KeyboardInterrupt

    monkeypatch.setattr(photo_set, "run_colmap", run_colmap)
    with pytest.raises(KeyboardInterrupt):
        undistort_photos("colmap", work_dir / "model", work_dir, POSES, work_dir / "set", 95)
    assert made == {"model", "set"}
