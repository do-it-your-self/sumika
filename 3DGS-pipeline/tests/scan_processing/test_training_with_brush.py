"""本物の Brush で小さな写真を学習し、できた Splat を本物の描画のソフトで描いて、写真と比べる。"""

from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pycolmap
import pytest
from PIL import Image

from scan_pipeline.installed_tools import InstalledTools
from scan_processing.programs import run_program
from scan_processing.splats.ply import read_splats
from scan_processing.splats.rendering import render_photos
from scan_processing.training import brush
from scan_processing.training.brush import SPLAT, TrainingPlan, train_splat
from scan_processing.training.scoring import measure_psnr
from tests.camera_models import look_from, make_model

PLAN = TrainingPlan(steps=600, growth_steps=400, max_splats=2_000, sh_degree=1)
# カメラから 2 m 先の壁は、1 m が 90 画素に写る
CAMERA = pycolmap.Camera(
    camera_id=1, model="PINHOLE", width=200, height=160, params=[180, 180, 100, 80]
)
# 1 色に塗った絵、左右や上下が逆の絵、隣の写真は、どれも 11 dB より低い
CLOSE_DB = 13
POSES = {f"{number}.png": look_from([0.2 * number, 0, 0]) for number in range(8)}


@pytest.fixture
def photo_set(work_dir: Path) -> Path:
    """横に 20 cm ずつ動きながら、色の付いた壁を正面から撮った写真。"""
    chance = np.random.default_rng(0)
    blocks = chance.integers(0, 256, (8, 17, 3), np.uint8)
    blocks = np.repeat(np.repeat(blocks, 20, axis=0), 20, axis=1)
    # Brush は、ファイルが十数 KB より小さい写真を読めない。ざらつきを足して、縮みにくくする
    grain = chance.integers(-10, 11, blocks.shape)
    wall = Image.fromarray((blocks + grain).clip(0, 255).astype(np.uint8))
    folder = work_dir / "photos"
    (folder / "images").mkdir(parents=True)
    for number, name in enumerate(POSES):
        left = 18 * number
        photo = wall.crop((left, 0, left + CAMERA.width, CAMERA.height))
        photo.save(folder / "images" / name)
    model = make_model(POSES, CAMERA)
    for x, y in chance.uniform([-1.1, -0.9], [2.6, 0.9], (300, 2)):
        model.add_point3D(np.array([x, y, 2]), pycolmap.Track(), np.full(3, 128, np.uint8))
    (folder / "sparse" / "0").mkdir(parents=True)
    model.write(folder / "sparse" / "0")
    return folder


def measure_closeness(tools: InstalledTools, splat: Path, photo_set: Path) -> list[float]:
    pictures = render_photos(tools.rendering_python, splat, make_model(POSES, CAMERA), [*POSES])
    return [
        measure_psnr(np.asarray(Image.open(photo_set / "images" / name)), picture)
        for name, picture in zip(POSES, pictures, strict=True)
    ]


def test_the_splat_looks_like_the_photos(
    tools: InstalledTools, photo_set: Path, work_dir: Path
) -> None:
    output = work_dir / "round_1"
    count = train_splat(tools.brush, photo_set, PLAN, output)
    splats = read_splats(output / SPLAT)
    assert 300 <= count == len(splats) <= PLAN.max_splats
    assert sum(name.startswith("f_rest_") for name in splats.dtype.names) == 9
    assert min(measure_closeness(tools, output / SPLAT, photo_set)) > CLOSE_DB


def test_goes_on_after_being_stopped(
    tools: InstalledTools, photo_set: Path, work_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def stop_before_the_end(command: Sequence[str | Path], *, cwd: Path, **details) -> None:
        run_program(command, cwd=cwd, **details)
        max(cwd.glob("*.ply")).unlink()
        assert sorted(path.name for path in cwd.glob("*.ply")) == ["201.ply", "402.ply"]
        raise KeyboardInterrupt

    output = work_dir / "round_1"
    with monkeypatch.context() as patch, pytest.raises(KeyboardInterrupt):
        patch.setattr(brush, "run_program", stop_before_the_end)
        train_splat(tools.brush, photo_set, PLAN, output)
    train_splat(tools.brush, photo_set, PLAN, output)
    assert min(measure_closeness(tools, output / SPLAT, photo_set)) > CLOSE_DB
