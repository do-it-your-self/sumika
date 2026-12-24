import csv
import re
import sqlite3
import tempfile
from collections.abc import Iterator
from contextlib import closing
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

import numpy as np
import pycolmap
import pytest
from PIL import Image

from scan_pipeline.errors import NeedsPerson
from scan_pipeline.installed_tools import InstalledTools
from scan_pipeline.records import decisions, stage_runs
from scan_pipeline.settings import load_settings
from scan_pipeline.stages import camera_positions, photo_set, position_repair
from scan_pipeline.workflow.runner import run_stages
from scan_processing.cameras.alignment import AlignmentCheck, SectionCheck, Spread
from scan_processing.cameras.matching import Device, guess_camera, match_photos
from scan_processing.video.selection import ScoredFrame, write_frame_table
from tests.camera_models import make_model
from tests.scan_pipeline.samples import write_settings

STAGES = (*camera_positions.STAGES, *position_repair.STAGES, *photo_set.STAGES)
# 標準の値と違う値にして、設定が計算まで届いていることを確かめる
SETTINGS = """
[stages.colmap_match]
focal_ratio = 0.7
[stages.align_reference]
landmark_every = 1
close_m = 0.05
[stages.prep_dataset]
quality = 60
"""
PHOTOS = 32
PAIRS = 431
DARK = "000150.jpg"
"""何も写っていない写真。位置は求まらない。"""
LANDMARKS = 40
CAMERA = pycolmap.Camera(
    model="OPENCV", width=1280, height=960, params=[1000, 1000, 640, 480, 0.05, -0.02, 0, 0]
)


@dataclass(frozen=True)
class PlacedHouse:
    """撮影位置を求めたあとの、合成した家。"""

    work_dir: Path
    cameras: Path
    truth: dict[str, pycolmap.Rigid3d]
    """動画の写真ごとの、本当の撮影位置（m）と向き。"""
    temporary: Path
    """流している間、一時フォルダーとして使われた場所。"""

    def model(self, name: str) -> pycolmap.Reconstruction:
        return pycolmap.Reconstruction(self.cameras / name)

    @property
    def placed(self) -> set[str]:
        """位置の求まった、動画の写真。

        GPU で特徴を探すと、まれに 1 枚の特徴が欠けて、その写真の位置が求まらないことがある。
        """
        return {image.name for image in self.model("relative_model").images.values()}

    def message(self, stage: str) -> str:
        [message] = [
            run.message
            for run in stage_runs(self.cameras).read()
            if run.stage == stage and run.finished_at is not None
        ]
        return message


@pytest.fixture(scope="module")
def house(tools: InstalledTools) -> Iterator[PlacedHouse]:
    with tempfile.TemporaryDirectory() as directory:
        # 日本語と空白の入ったパスでも動くことを、あわせて確かめる
        work_dir = Path(directory).resolve() / "家 1"
        temporary = work_dir / "temporary"
        temporary.mkdir(parents=True)
        truth = _write_photos(work_dir / "house")
        settings = load_settings(write_settings(work_dir, SETTINGS), work_dir, STAGES)
        with pytest.MonkeyPatch.context() as patch:
            for name in ("TEMP", "TMP", "TMPDIR"):
                patch.setenv(name, str(temporary))
            run_stages(STAGES, settings, tools)
        yield PlacedHouse(work_dir, settings.folders.cameras, truth, temporary)


def _write_photos(house: Path) -> dict[str, pycolmap.Rigid3d]:
    """同じ模様を、動画と、基準のスキャンの 2 台のカメラで撮る。"""
    pycolmap.set_random_seed(0)
    options = pycolmap.SyntheticDatasetOptions()
    options.num_rigs, options.num_cameras_per_rig, options.num_frames_per_rig = 2, 1, LANDMARKS
    options.num_points3D, options.num_points2D_without_point3D = 300, 0
    options.camera_width, options.camera_height = CAMERA.width, CAMERA.height
    options.camera_model_id = pycolmap.CameraModelId.OPENCV
    options.camera_params = CAMERA.params
    world = pycolmap.synthesize_dataset(options)
    drawn = house / "drawn"
    drawn.mkdir(parents=True)
    pycolmap.synthesize_images(pycolmap.SyntheticImageOptions(), world, drawn)
    images = sorted(world.images.values(), key=lambda image: image.name)

    truth, frames = {}, []
    (house / "frames" / "photos").mkdir(parents=True)
    for index, image in enumerate(images[:PHOTOS]):
        frame = ScoredFrame(30 * index, 0, float(index), 0.1 + index / 1000)
        frames.append(frame)
        photo = Image.open(drawn / image.name).convert("RGB")
        if frame.photo_name == DARK:
            photo = Image.new("RGB", photo.size)
        else:
            truth[frame.photo_name] = image.cam_from_world()
        photo.save(house / "frames" / "photos" / frame.photo_name, quality=95)
    write_frame_table(house / "frames" / "frames.csv", frames)

    (house / "reference" / "images").mkdir(parents=True)
    (house / "reference" / "sparse" / "0").mkdir(parents=True)
    poses = {}
    for index, image in enumerate(images[LANDMARKS:]):
        poses[f"{index}.png"] = image.cam_from_world()
        (drawn / image.name).rename(house / "reference" / "images" / f"{index}.png")
    make_model(poses, CAMERA).write(house / "reference" / "sparse" / "0")
    return truth


def test_finds_where_the_photos_were_taken_in_metres(house: PlacedHouse) -> None:
    assert house.placed <= set(house.truth)
    assert len(house.placed) >= len(house.truth) - 2
    images = {image.name: image for image in house.model("photos/sparse/0").images.values()}
    assert set(images) == house.placed
    for name, image in images.items():
        truth = house.truth[name]
        assert np.linalg.norm(image.projection_center() - truth.tgt_origin_in_src()) < 0.02
        assert np.degrees(image.cam_from_world().rotation.angle_to(truth.rotation)) < 0.3


def test_aligning_does_not_move_the_photos_against_each_other(house: PlacedHouse) -> None:
    before, after = house.model("relative_model"), house.model("aligned/model")
    relative, metric = (
        np.array([model.find_image_with_name(name).projection_center() for name in house.placed])
        for model in (before, after)
    )
    assert np.abs(pycolmap.estimate_sim3d(relative, metric) * relative - metric).max() < 1e-9
    [camera] = before.cameras.values()
    cameras = {image.name.split("/")[0]: image.camera for image in after.images.values()}
    assert cameras[min(house.placed)].params.tolist() == camera.params.tolist()
    assert cameras["images"].params.tolist() == CAMERA.params.tolist()


def test_every_other_photo_is_compared_with_the_landmarks(house: PlacedHouse) -> None:
    with pycolmap.Database.open(house.cameras / "aligned" / "database.db") as matches:
        assert matches.num_verified_image_pairs() == PAIRS + LANDMARKS * PHOTOS // 2


def test_the_photo_set_has_only_the_placed_photos_of_the_video(house: PlacedHouse) -> None:
    photos = house.cameras / "photos"
    assert {path.name for path in (photos / "images").iterdir()} == house.placed
    with (photos / "frames.csv").open(encoding="utf-8") as file:
        names = {f"{int(row['frame']):06}.jpg" for row in csv.DictReader(file)}
    assert names == house.placed
    photo = Image.open(photos / "images" / min(house.placed))
    same_quality = house.work_dir / "same.jpg"
    photo.save(same_quality, quality=60)
    assert photo.quantization == Image.open(same_quality).quantization


def test_photos_to_score_with_are_not_used_for_training(house: PlacedHouse) -> None:
    held_out = (house.cameras / "held_out.txt").read_text(encoding="utf-8").split()
    training = {path.name for path in (house.cameras / "training_photos" / "images").iterdir()}
    # 前の写真ほどくっきりしているので、始めの 20 枚と、残りの 12 枚の、それぞれ最初の写真になる
    later = {name for name in house.placed if name >= "000600.jpg"}
    assert held_out == [min(house.placed), min(later)]
    assert training == house.placed - {*held_out}


def test_tells_the_result_of_every_stage(house: PlacedHouse) -> None:
    [photos, pairs, found] = map(int, re.findall(r"\d+", house.message("colmap_match")))
    assert (photos, pairs) == (PHOTOS, PAIRS)
    # 何も写っていない写真と組にした 25 組では、同じ点は見つからない
    assert 300 < found <= PAIRS - 25
    placed = len(house.placed)
    assert house.message("colmap_map") == f"32 枚のうち {placed} 枚の位置が求まりました"
    text = (house.cameras / "aligned" / "check.json").read_text(encoding="utf-8")
    check = AlignmentCheck.model_validate_json(text)
    assert (check.photos, check.photos_placed) == (PHOTOS, placed)
    assert check.landmarks_tried == LANDMARKS
    assert house.message("align_reference") == (
        f"目印 40 枚のうち {check.landmarks} 枚の位置が求まり、"
        f"{check.close} 枚が 0.05 m 以内に重なりました"
        f"（ずれの中央値 {check.position_m.median} m・{check.rotation_deg.median} 度）"
    )
    assert house.message("prep_dataset") == f"{placed} 枚のゆがみを取り、2 枚を採点用に分けました"


def test_leaves_only_what_the_stages_make(house: PlacedHouse) -> None:
    outputs = {output for stage in STAGES for output in stage.outputs}
    assert {path.name for path in house.cameras.iterdir()} == {*outputs, "records"}
    assert list(house.temporary.iterdir()) == []


def test_photos_aligned_to_another_reference_are_not_taken_for_finished(house: PlacedHouse) -> None:
    path = write_settings(house.work_dir, SETTINGS)
    text = path.read_text(encoding="utf-8").replace("house/reference", "house/other")
    path.write_text(text, encoding="utf-8")
    with pytest.raises(NeedsPerson) as error:
        run_stages(STAGES, load_settings(path, house.work_dir, STAGES), None)
    assert "--rerun-from align_reference" in str(error.value)
    assert "inputs.reference: house/reference → house/other" in str(error.value)


def test_no_photo_set_is_made_before_the_positions_are_accepted() -> None:
    names = [stage.name for stage in STAGES]
    assert names.index("alignment_gate") < names.index("prep_dataset")


def test_waits_for_a_person_when_the_photos_are_out_of_place(work_dir: Path) -> None:
    [gate] = [stage for stage in STAGES if stage.name == "alignment_gate"]
    near = Spread(median=0.01, p90=0.02, max=0.03)
    check = AlignmentCheck(
        photos=500,
        photos_placed=490,
        unplaced=[],
        sections=[
            SectionCheck(start_s=12, end_s=70, photos=490, in_place=False, off_m=2.7, turn_deg=25)
        ],
        photos_checked=400,
        photos_doubtful=0,
        landmarks_tried=42,
        landmarks=40,
        close=36,
        close_m=0.1,
        position_m_of_close=near,
        rotation_deg_of_close=near,
        position_m=near,
        rotation_deg=near,
        worst=[],
    )
    cameras = work_dir / "house" / "cameras-1"
    (cameras / "aligned").mkdir(parents=True)
    (cameras / "aligned" / "check.json").write_text(check.model_dump_json(), encoding="utf-8")

    settings = load_settings(write_settings(work_dir), work_dir, [gate])
    with pytest.raises(NeedsPerson, match=r"70\.0 秒の 490 枚（2\.7 m") as error:
        run_stages([gate], settings, None)
    more_landmarks = "[stages.align_reference] の landmark_every"
    for how_to_redo in (more_landmarks, "[stages.repair_register]", "--rerun-from"):
        assert how_to_redo in str(error.value)
    [mark] = re.findall(
        r'\[answers\.alignment_acceptance\] に material = "(\w+)"', str(error.value)
    )
    text = f"""
[judges]
alignment_acceptance = "human"
[answers.alignment_acceptance]
material = "{mark}"
accept = true
reason = "ずれているのは庭だけ"
"""
    settings = load_settings(write_settings(work_dir, text), work_dir, [gate])
    run_stages([gate], settings, None)
    assert stage_runs(cameras).read()[-1].message.endswith("ずれているのは庭だけ")
    assert [decision.judge for decision in decisions(cameras).read()] == ["rule", "human"]

    # 計算し直した別の結果には、前の答えを使わない
    worse = check.model_copy(update={"close": 21})
    (cameras / "aligned" / "check.json").write_text(worse.model_dump_json(), encoding="utf-8")
    with pytest.raises(NeedsPerson, match="今の材料を見て決めたものではない"):
        run_stages([gate], settings, None, rerun_from="alignment_gate")


def test_matching_continues_from_the_pairs_that_are_done(
    house: PlacedHouse, tools: InstalledTools, work_dir: Path
) -> None:
    photos = house.work_dir / "house" / "frames" / "photos"
    names = sorted(path.name for path in photos.iterdir())[:4]
    camera = guess_camera(photos / names[0], 0.7)
    pairs = list(combinations(names, 2))
    database = work_dir / "matches.db"
    match_photos(tools.colmap, database, photos, names, camera, pairs[:2], Device.GPU)
    with closing(sqlite3.connect(database)) as connection, connection:
        # 済んだ組に印を付ける。もう一度見比べれば、消えてしまう
        connection.execute("update two_view_geometries set config = 7")
    match_photos(tools.colmap, database, photos, names, camera, pairs, Device.GPU)
    with closing(sqlite3.connect(database)) as connection:
        rows = connection.execute("select config from two_view_geometries").fetchall()
    assert (len(rows), rows.count((7,))) == (6, 2)
