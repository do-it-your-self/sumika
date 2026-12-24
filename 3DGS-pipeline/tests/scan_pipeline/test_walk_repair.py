"""歩いて撮った動画の途中の区間が、間違った場所に置かれたときの、位置合わせからの通し。"""

import tempfile
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pycolmap
import pytest

from scan_pipeline.installed_tools import InstalledTools
from scan_pipeline.records import stage_runs
from scan_pipeline.settings import load_settings
from scan_pipeline.stages import camera_positions, photo_set, position_repair
from scan_pipeline.workflow.runner import run_stages
from scan_processing.cameras.colmap import run_colmap
from scan_processing.video.selection import ScoredFrame, write_frame_table
from tests.camera_models import make_model
from tests.scan_pipeline.samples import write_settings

[MATCH, _, ALIGN] = camera_positions.STAGES
STAGES = (MATCH, ALIGN, *position_repair.STAGES, *photo_set.STAGES)
SETTINGS = """
[stages.colmap_match]
focal_ratio = 0.75
[stages.align_reference]
landmark_every = 2
[stages.repair_register]
reference_every = 1
"""
PHOTOS = 42
MOVED = range(16, 30)
"""間違った場所に置かれる写真。"""
MOVE = pycolmap.Sim3d(1.4, pycolmap.Rotation3d(np.array([0.1, 0.4, 0])), np.array([5, 0.3, 4]))
RELATIVE = pycolmap.Sim3d(0.3, pycolmap.Rotation3d(np.array([1.0, 0, 0.5])), np.array([1, 2, 3]))
"""大きさと向きの決まっていない、家の座標に合わせる前のモデルへの動かし方。"""
VIDEO_CAMERA = pycolmap.Camera(
    model="OPENCV", width=1280, height=960, params=[1000, 1000, 640, 480, 0, 0, 0, 0]
)
REFERENCE_CAMERA = pycolmap.Camera(
    model="PINHOLE", width=1200, height=900, params=[900, 900, 600, 450]
)


@dataclass(frozen=True)
class RepairedWalk:
    cameras: Path
    truth: dict[str, pycolmap.Rigid3d]
    """動画の写真ごとの、本当の撮影位置（m）と向き。"""

    def misses(self, model: str) -> dict[str, float]:
        """位置の求まった動画の写真ごとの、本当の撮影位置からのずれ（m）。"""
        centers = {
            image.name: image.projection_center()
            for image in pycolmap.Reconstruction(self.cameras / model).images.values()
            if image.name in self.truth
        }
        return {
            name: np.linalg.norm(center - self.truth[name].tgt_origin_in_src())
            for name, center in centers.items()
        }

    def message(self, stage: str) -> str:
        return [run for run in stage_runs(self.cameras).read() if run.stage == stage][-1].message


def _walk(count: int, sway: float) -> list[pycolmap.Rigid3d]:
    """8 m 進みながら、上下左右を見回す。sway を変えると、少し違う道筋になる。"""
    poses = []
    for step in np.linspace(0, 41, count):
        center = np.array([0.2 * step, 0.1 * np.sin(step + sway), 0.3 * np.sin(step / 5 + sway)])
        turn = [
            0.2 * np.sin(step / 3 + sway),
            0.26 * np.sin(step / 4 + sway),
            0.1 * np.cos(step / 5),
        ]
        rotation = pycolmap.Rotation3d(np.array(turn))
        poses.append(pycolmap.Rigid3d(rotation, -(rotation.matrix() @ center)))
    return poses


def _take_photos(
    folder: Path, camera: pycolmap.Camera, poses: dict[str, pycolmap.Rigid3d], points: np.ndarray
) -> None:
    """点の模様は番号で決まるので、別のカメラで撮った写真にも、同じ点が同じ模様で写る。"""
    folder.mkdir(parents=True)
    model = make_model(poses, camera, points_seen=dict.fromkeys(poses, 0))
    [camera] = model.cameras.values()
    tracks = [pycolmap.Track() for _ in points]
    for image in model.images.values():
        places = image.cam_from_world() * points
        pixels = camera.img_from_cam(places)
        in_front, size = places[:, 2] > 0.5, [camera.width, camera.height]
        inside = in_front & (pixels > 0).all(axis=1) & (pixels < size).all(axis=1)
        seen = np.flatnonzero(inside)
        image.points2D = pycolmap.Point2DList([pycolmap.Point2D(pixels[index]) for index in seen])
        for number, index in enumerate(seen):
            tracks[index].add_element(image.image_id, number)
    gray = np.array([200, 200, 200], np.uint8)
    for number, (place, track) in enumerate(zip(points, tracks, strict=True), start=1):
        if track.length():
            model.add_point3D_with_id(number, pycolmap.Point3D(xyz=place, track=track, color=gray))
    pycolmap.synthesize_images(pycolmap.SyntheticImageOptions(), model, folder)


def _write_model_with_a_moved_section(
    colmap: str, house: Path, truth: dict[str, pycolmap.Rigid3d]
) -> None:
    """対応の付いた写真の一部を動かして、点を作る。動かした写真とほかの写真は、点を共有しない。"""
    poses = {}
    for index, (name, pose) in enumerate(truth.items()):
        if index in MOVED:
            pose = MOVE.transform_camera_world(pose)
        poses[name] = RELATIVE.transform_camera_world(pose)
    output = house / "cameras-1" / "relative_model"
    output.mkdir()
    # 写真の番号は、対応を付けたときに 1 から付いている
    make_model(poses, VIDEO_CAMERA, dict.fromkeys(poses, 0), first_id=1).write(output)
    options = {
        "database_path": house / "cameras-1" / "matches" / "database.db",
        "image_path": house / "frames" / "photos",
        "input_path": output,
        "output_path": output,
    }
    run_colmap(colmap, "point_triangulator", options)


@pytest.fixture(scope="module")
def walk(tools: InstalledTools) -> Iterator[RepairedWalk]:
    with tempfile.TemporaryDirectory() as directory:
        work_dir = Path(directory).resolve()
        house = work_dir / "house"
        pycolmap.set_random_seed(0)
        points = np.random.default_rng(0).uniform([-4, -2, 2.5], [13, 2, 6], (1200, 3))
        frames = [ScoredFrame(30 * index, 0, 0.5 * index, 0.1) for index in range(PHOTOS)]
        names = [frame.photo_name for frame in frames]
        truth = dict(zip(names, _walk(PHOTOS, sway=0), strict=True))
        _take_photos(house / "frames" / "photos", VIDEO_CAMERA, truth, points)
        write_frame_table(house / "frames" / "frames.csv", frames)
        known = {f"{index:02}.png": pose for index, pose in enumerate(_walk(64, sway=1))}
        _take_photos(house / "reference" / "images", REFERENCE_CAMERA, known, points)
        (house / "reference" / "sparse" / "0").mkdir(parents=True)
        make_model(known, REFERENCE_CAMERA).write(house / "reference" / "sparse" / "0")

        settings = load_settings(write_settings(work_dir, SETTINGS), work_dir, STAGES)
        run_stages([MATCH], settings, tools)
        _write_model_with_a_moved_section(tools.colmap, house, truth)
        run_stages(STAGES, settings, tools)
        yield RepairedWalk(settings.folders.cameras, truth)


def test_a_section_in_the_wrong_place_is_put_back(walk: RepairedWalk) -> None:
    before, after = walk.misses("aligned/model"), walk.misses("photos/sparse/0")
    assert min(before[name] for name in list(walk.truth)[MOVED.start : MOVED.stop]) > 1
    # GPU で特徴を探すと、まれに 1 枚の写真の特徴が欠けて、位置が求まらない
    assert len(after) >= PHOTOS - 2
    assert max(after.values()) < 0.03


def test_tells_how_the_walk_was_repaired(walk: RepairedWalk) -> None:
    assert "確かめられていない 1 か所を、" in walk.message("repair_register")
    moved = "3 個の区間のうち 3 個を目印に合わせて動かしました。計算し直しても"
    assert walk.message("repair_move").startswith(moved)
    assert walk.message("repair_trim") == "道筋から外れた写真はありません"
    assert walk.message("alignment_gate").startswith("撮影位置を受け入れました")
