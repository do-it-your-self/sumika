from pathlib import Path

import numpy as np
import pycolmap
import pytest
from PIL import Image
from scipy import ndimage

from scan_processing.training.eye_views import EyeViewPlan, place_eye_views
from scan_processing.training.second_set import choose_sharp, make_second_set
from tests.camera_models import PINHOLE, look_from, make_model

PLAN = EyeViewPlan(
    places=1, turns_deg=(0, 90), eye_height_m=1.5, width=64, height=36, focal_ratio=0.5
)


def write_gray(path: Path, value: int, size: tuple[int, int]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, (value,) * 3).save(path)
    return path


def read_gray(path: Path) -> int:
    with Image.open(path) as picture:
        return picture.convert("L").getpixel((20, 20))


def test_adds_the_chosen_views_to_the_photos_of_even_brightness(work_dir: Path) -> None:
    photos = work_dir / "photos"
    for name, value in {"000030.jpg": 120, "000060.jpg": 80}.items():
        write_gray(photos / "images" / name, value, (PINHOLE.width, PINHOLE.height))
    (photos / "sparse" / "0").mkdir(parents=True)
    poses = {"000030.jpg": look_from([1, 2, 3]), "000060.jpg": look_from([4, 5, 6])}
    make_model(poses).write(photos / "sparse" / "0")
    views = place_eye_views([look_from([7, -1.6, 9])], np.empty((0, 3)), PLAN)
    chosen = write_gray(work_dir / "restored" / "eye_000_1.png", 50, (64, 36))
    gains = {"000030.jpg": np.array([1.2] * 3), "000060.jpg": np.array([0.8] * 3)}

    output = work_dir / "second"
    make_second_set(photos, gains, views, [chosen], output, repeats=2, quality=95)

    copies = ["eye_000_1_0.jpg", "eye_000_1_1.jpg"]
    files = {path.name: path for path in (output / "images").iterdir()}
    assert {name: read_gray(path) for name, path in files.items()} == {
        "000030.jpg": pytest.approx(100, abs=1),
        "000060.jpg": pytest.approx(100, abs=1),
        **dict.fromkeys(copies, pytest.approx(50, abs=1)),
    }
    assert files[copies[0]].samefile(files[copies[1]])
    model = pycolmap.Reconstruction(output / "sparse" / "0")
    images = {image.name: image for image in model.images.values()}
    assert images.keys() == files.keys()
    view = views.find_image_with_name("eye_000_1.png").cam_from_world().matrix()
    for name in copies:
        assert images[name].cam_from_world().matrix() == pytest.approx(view)
        camera = model.camera(images[name].camera_id)
        assert (camera.width, camera.params.tolist()) == (64, [32, 32, 32, 18])
    for name, pose in poses.items():
        assert images[name].cam_from_world().matrix() == pytest.approx(pose.matrix())
        assert model.camera(images[name].camera_id).width == PINHOLE.width
    # 学習は、この点から始める
    assert model.num_points3D() == 2


def test_chooses_the_views_that_are_not_blurred(work_dir: Path) -> None:
    sharp = np.random.default_rng(0).integers(0, 255, (36, 64)).astype(np.float32)
    for name, spread in {"b.png": 0, "a.png": 4, "c.png": 0}.items():
        picture = ndimage.gaussian_filter(sharp, spread).astype(np.uint8)
        Image.fromarray(picture).save(work_dir / name)
    assert [path.name for path in choose_sharp(work_dir, 0.46)] == ["b.png", "c.png"]
    assert len(choose_sharp(work_dir, 1)) == 3
