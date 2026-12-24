import sys
from pathlib import Path

import numpy as np
import pycolmap
import pytest

from scan_pipeline.installed_tools import InstalledTools
from scan_processing.errors import ProcessingError
from scan_processing.splats.rendering import render_photos
from tests.camera_models import PINHOLE, look_from, make_model
from tests.splat_files import write_splats

RED = {"f_dc_0": 1.7, "f_dc_1": -1.7, "f_dc_2": -1.7}


def draw(
    tools: InstalledTools,
    splat: Path,
    poses: dict[str, pycolmap.Rigid3d],
    camera: pycolmap.Camera = PINHOLE,
) -> list:
    return [*render_photos(tools.rendering_python, splat, make_model(poses, camera), [*poses])]


def test_draws_the_splat_where_the_camera_would_see_it(
    tools: InstalledTools, work_dir: Path
) -> None:
    point = np.array([1.0, 0.5, 4.0])
    write_splats(work_dir / "splat.ply", [point], **RED)
    poses = {"b.jpg": look_from([0.5, 0, 0], 10), "a.jpg": look_from([0, 0.5, 1], -20)}
    # レンズの中心が、画像の真ん中から外れている
    camera = pycolmap.Camera(model="PINHOLE", width=100, height=80, params=[90, 110, 35, 46])
    pictures = draw(tools, work_dir / "splat.ply", poses, camera)
    for picture, pose in zip(pictures, poses.values(), strict=True):
        assert picture.shape == (80, 100, 3)
        rows, columns = np.nonzero(picture[:, :, 0] > 100)
        seen = camera.img_from_cam(pose * point)
        # 画素の真ん中は 0.5 ずれている
        assert [columns.mean() + 0.5, rows.mean() + 0.5] == pytest.approx(seen.tolist(), abs=0.6)
        assert picture[:, :, 1:].max() < 30


def test_the_colors_change_with_the_side_they_are_seen_from(
    tools: InstalledTools, work_dir: Path
) -> None:
    # 赤・緑・青の順に、奥から見るか手前から見るかで変わる強さ。粒ごとに 1 色だけを変える
    strength = {f"f_rest_{number}": [0, 0, 0] for number in (1, 4, 7)}
    for splat, values in enumerate(strength.values()):
        values[splat] = 0.5
    centers = [[-0.3, 0, 0], [0, 0, 0], [0.3, 0, 0]]
    write_splats(work_dir / "splat.ply", centers, **strength)
    poses = {"front.jpg": look_from([0, 0, -1]), "back.jpg": look_from([0, 0, 1], 180)}
    front, back = draw(tools, work_dir / "splat.ply", poses)
    for splat, column in enumerate((23, 50, 77)):
        # 反対側から見ると、左右が入れ替わる
        seen = front[40, column - 1].astype(int), back[40, 100 - column].astype(int)
        changes = (seen[0] - seen[1]).tolist()
        assert changes.pop(splat) > 60
        assert changes == [0, 0]


def test_tells_why_nothing_was_drawn(work_dir: Path) -> None:
    write_splats(work_dir / "splat.ply", [[0, 0, 5]])
    model = make_model({"a.jpg": look_from([0, 0, 0])})
    # この環境の Python には、描画に使うライブラリーが無い
    with pytest.raises(ProcessingError, match="No module named"):
        list(render_photos(sys.executable, work_dir / "splat.ply", model, ["a.jpg"]))
