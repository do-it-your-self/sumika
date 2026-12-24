from collections.abc import Iterator, Sequence
from dataclasses import replace
from pathlib import Path

import numpy as np
import pycolmap
import pytest
from PIL import Image

from scan_processing.training import eye_views
from scan_processing.training.eye_views import (
    EyeViewPlan,
    draw_views,
    place_eye_views,
)
from tests.camera_models import look_from

# y は下を向く。床の高さを 0 とする
FLOOR = np.array([[1 + x / 20, 0, 2 + z / 20] for x in range(-6, 7) for z in range(-6, 7)])
PLAN = EyeViewPlan(
    places=2, turns_deg=(0, 90), eye_height_m=1.5, width=64, height=36, focal_ratio=0.5
)


def look_down(center: Sequence[float], turn_deg: float) -> pycolmap.Rigid3d:
    """縦の軸のまわりに回してから、40 度うつむく。"""
    level = look_from(center, turn_deg)
    down = pycolmap.Rotation3d(np.array([np.radians(40), 0, 0]))
    return pycolmap.Rigid3d(down * level.rotation, down * level.translation)


def test_views_look_level_from_the_eye_height_along_the_walk() -> None:
    path = [look_down([1 + number / 100, -1.6, 2], 10 * number) for number in range(10)]
    views = place_eye_views(path, FLOOR, PLAN)

    names = [f"eye_{place:03}_{turn}.png" for place in range(2) for turn in range(2)]
    assert sorted(image.name for image in views.images.values()) == names
    poses = [views.find_image_with_name(name).cam_from_world() for name in names]
    # 道筋を 2 つに分けた、それぞれの真ん中
    for walker, view in zip((path[2], path[7]), (poses[0], poses[2]), strict=True):
        eye, head = view.tgt_origin_in_src(), walker.tgt_origin_in_src()
        assert eye[[0, 2]].tolist() == pytest.approx(head[[0, 2]].tolist())
        assert eye[1] == pytest.approx(-1.5, abs=0.03)
        ahead = walker.rotation.matrix()[2] * [1, 0, 1]
        assert view.rotation.matrix()[2].tolist() == pytest.approx(
            (ahead / np.linalg.norm(ahead)).tolist()
        )
        assert view.rotation.matrix()[1].tolist() == pytest.approx([0, 1, 0])


def test_a_turn_goes_to_the_right() -> None:
    views = place_eye_views([look_from([1, -1.6, 2], 30)], FLOOR, PLAN)
    straight, right = (
        views.find_image_with_name(f"eye_000_{turn}.png").cam_from_world().rotation.matrix()
        for turn in range(2)
    )
    assert right[2].tolist() == pytest.approx(straight[0].tolist())


def test_the_views_share_one_lens() -> None:
    views = place_eye_views([look_from([1, -1.6, 2])], FLOOR, PLAN)
    [camera] = views.cameras.values()
    assert (camera.model_name, camera.width, camera.height) == ("PINHOLE", 64, 36)
    assert camera.params.tolist() == [32, 32, 32, 18]


def test_a_short_walk_has_fewer_places() -> None:
    path = [look_from([1, -1.6, 2])] * 3
    views = place_eye_views(path, FLOOR, replace(PLAN, places=200))
    assert views.num_images() == 3 * 2


def test_guesses_the_eye_height_where_the_ground_was_not_seen() -> None:
    views = place_eye_views([look_from([9, -1.7, 2])], FLOOR, PLAN)
    eye = views.find_image_with_name("eye_000_0.png").cam_from_world().tgt_origin_in_src()
    # 頭の高さを 1.6 m とみなす
    assert eye[1] == pytest.approx(-1.7 + 1.6 - 1.5)


def test_draws_each_view_into_its_own_file(work_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def draw(
        _python: str, _splat: Path, model: pycolmap.Reconstruction, names: Sequence[str]
    ) -> Iterator[np.ndarray]:
        for name in names:
            yield np.full((36, 64, 3), model.find_image_with_name(name).image_id, np.uint8)

    monkeypatch.setattr(eye_views, "render_photos", draw)
    path = [look_from([1, -1.6, 2]), look_from([2, -1.6, 2])]
    draw_views("python", Path("splat.ply"), place_eye_views(path, FLOOR, PLAN), work_dir / "out")
    views = pycolmap.Reconstruction(work_dir / "out" / "sparse" / "0")
    assert views.num_images() == 4
    for image in views.images.values():
        with Image.open(work_dir / "out" / "images" / image.name) as picture:
            assert picture.size == (64, 36)
            assert picture.getpixel((5, 5)) == (image.image_id,) * 3
