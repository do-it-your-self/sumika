import io
import json
import zipfile
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from scan_pipeline.installed_tools import InstalledTools
from scan_processing.splats.ply import read_splats
from scan_processing.splats.web import make_web_splat, read_back
from tests.splat_files import write_splats

# どの座標も 0.5 刻み。学習の座標なので、y は下を向く
CENTERS = np.stack(np.meshgrid(range(-2, 3), range(-1, 3), range(-3, 3)), axis=-1).reshape(-1, 3)
CENTERS = CENTERS / 2 + 0.25


@pytest.fixture
def splat(work_dir: Path) -> Path:
    write_splats(work_dir / "splat.ply", CENTERS)
    return work_dir / "splat.ply"


def read_centers(path: Path) -> np.ndarray:
    splats = read_splats(path)
    return np.stack([splats[axis] for axis in "xyz"], axis=1).astype(float)


def in_order(centers: np.ndarray) -> list[list[float]]:
    return sorted(((centers * 4).round() / 4 + 0.0).tolist())


def test_the_height_points_up_for_the_browser(
    tools: InstalledTools, splat: Path, work_dir: Path
) -> None:
    make_web_splat(tools.splat_transform, splat, None, work_dir / "web.sog")
    read_back(tools.splat_transform, work_dir / "web.sog", work_dir / "web.ply")
    assert in_order(read_centers(work_dir / "web.ply")) == in_order(CENTERS * [1, -1, -1])


def test_keeps_only_what_is_in_the_box(tools: InstalledTools, splat: Path, work_dir: Path) -> None:
    low, high = np.array([-0.5, -1, -0.75 - 0.1]), np.array([1, 0.5, 1.5])
    make_web_splat(tools.splat_transform, splat, (low, high), work_dir / "web.sog")
    read_back(tools.splat_transform, work_dir / "web.sog", work_dir / "web.ply")
    centers = CENTERS * [1, -1, -1]
    inside = centers[((centers > low) & (centers < high)).all(axis=1)]
    assert 0 < len(inside) < len(centers) / 2
    assert in_order(read_centers(work_dir / "web.ply")) == in_order(inside)


def test_the_splats_read_back_are_in_the_order_of_the_web_file(
    tools: InstalledTools, splat: Path, work_dir: Path
) -> None:
    make_web_splat(tools.splat_transform, splat, None, work_dir / "web.sog")
    read_back(tools.splat_transform, work_dir / "web.sog", work_dir / "web.ply")
    centers = read_centers(work_dir / "web.ply")
    assert centers == pytest.approx(read_sog_centers(work_dir / "web.sog"), abs=1e-4)
    # 並べ替えられるので、もとの順のままだと思って名前を付けると、ずれる
    assert np.abs(centers - CENTERS * [1, -1, -1]).max() > 0.4


def read_sog_centers(path: Path) -> np.ndarray:
    """.sog は、粒 1 つを 1 画素にして、位置の上の桁と下の桁を、2 枚の画像に分けて持つ。"""
    with zipfile.ZipFile(path) as archive:
        meta = json.loads(archive.read("meta.json"))
        lower, upper = (
            np.asarray(Image.open(io.BytesIO(archive.read(name))).convert("RGB")).reshape(-1, 3)
            for name in meta["means"]["files"]
        )
    assert meta["version"] == 2
    low, high = np.array(meta["means"]["mins"]), np.array(meta["means"]["maxs"])
    values = (lower + upper * 256.0)[: meta["count"]] / 65535 * (high - low) + low
    return np.sign(values) * np.expm1(np.abs(values))
