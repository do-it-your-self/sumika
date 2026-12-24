"""撮影位置を求められないときに、何を直せばよいかを伝えることのテスト。"""

from collections.abc import Sequence
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

from scan_pipeline.errors import PipelineError
from scan_pipeline.installed_tools import InstalledTools
from scan_pipeline.records import stage_runs
from scan_pipeline.settings import load_settings
from scan_pipeline.stages import camera_positions
from scan_pipeline.stages.camera_positions import STAGES
from scan_pipeline.workflow.runner import run_stages
from scan_pipeline.workflow.stage import Stage
from scan_processing.cameras.matching import Device
from scan_processing.errors import ProcessingError, ProgramFailed
from scan_processing.video.selection import ScoredFrame, write_frame_table
from tests.camera_models import PINHOLE, look_from, make_model
from tests.scan_pipeline.samples import write_settings

[MATCH, SOLVE, ALIGN] = STAGES
FAKE_TOOLS = SimpleNamespace(colmap="colmap")


def write_photos(work_dir: Path, pictures: list[Image.Image]) -> None:
    """動画から選んだ写真。"""
    photos = work_dir / "house" / "frames" / "photos"
    photos.mkdir(parents=True)
    frames = [ScoredFrame(number, 0, number, 0.1) for number in range(len(pictures))]
    write_frame_table(photos.parent / "frames.csv", frames)
    for frame, picture in zip(frames, pictures, strict=True):
        picture.save(photos / frame.photo_name)


def draw(seed: int, columns: int = 32) -> Image.Image:
    blocks = np.random.default_rng(seed).integers(0, 256, (24, columns), np.uint8)
    return Image.fromarray(blocks).resize((20 * columns, 480), Image.Resampling.NEAREST)


def write_unrelated_photos(work_dir: Path) -> None:
    write_photos(work_dir, [draw(seed) for seed in range(3)])


def write_reference(work_dir: Path, photos: int) -> Path:
    reference = work_dir / "house" / "reference"
    (reference / "images").mkdir(parents=True)
    (reference / "sparse" / "0").mkdir(parents=True)
    poses = {f"{number:03}.png": look_from([number, 0, 0]) for number in range(photos)}
    make_model(poses).write(reference / "sparse" / "0")
    for name in poses:
        Image.new("L", (PINHOLE.width, PINHOLE.height)).save(reference / "images" / name)
    return reference


def test_a_pc_without_a_gpu(
    tools: InstalledTools, work_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_unrelated_photos(work_dir)
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "-1")
    with pytest.raises(ProgramFailed, match="nvidia-smi で GPU が見えること"):
        run_stages([MATCH], load_settings(write_settings(work_dir), work_dir, [MATCH]), tools)


def test_photos_are_compared_without_a_gpu_when_the_settings_say_so(
    tools: InstalledTools, work_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    wall = draw(0, columns=40)
    write_photos(work_dir, [wall.crop((shift, 0, shift + 640, 480)) for shift in (0, 60, 150)])
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "-1")
    text = '[stages.colmap_match]\ndevice = "cpu"'
    settings = load_settings(write_settings(work_dir, text), work_dir, [MATCH])
    run_stages([MATCH], settings, tools)
    message = stage_runs(settings.folders.cameras).read()[-1].message
    assert message == "3 枚の写真の 3 組を見比べ、3 組で同じ点が見つかりました"
    assert camera_positions.read_device(settings.folders.cameras) is Device.CPU


def test_photos_that_have_nothing_in_common(tools: InstalledTools, work_dir: Path) -> None:
    write_unrelated_photos(work_dir)
    stages = [MATCH, SOLVE]
    with pytest.raises(ProgramFailed, match=r"\[stages.colmap_match\] の focal_ratio が"):
        run_stages(stages, load_settings(write_settings(work_dir), work_dir, stages), tools)


def test_matching_goes_on_with_what_is_left_of_the_last_run(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_unrelated_photos(work_dir)
    settings = load_settings(write_settings(work_dir), work_dir, [MATCH])
    left = []

    def match_photos(_colmap: str, database: Path, *_: object) -> None:
        left.append(database.exists())
        database.touch()
        if len(left) == 1:
            raise ProgramFailed("途中で止まりました")

    monkeypatch.setattr(camera_positions, "match_photos", match_photos)
    monkeypatch.setattr(camera_positions, "count_matched_pairs", lambda _: 3)
    with pytest.raises(ProgramFailed):
        run_stages([MATCH], settings, FAKE_TOOLS)
    run_stages([MATCH], settings, FAKE_TOOLS)
    assert left == [False, True]


def run(work_dir: Path, stages: Sequence[Stage], landmark_every: int) -> None:
    text = f"[stages.align_reference]\nlandmark_every = {landmark_every}"
    settings = load_settings(write_settings(work_dir, text), work_dir, stages)
    run_stages(stages, settings, FAKE_TOOLS)


@pytest.mark.parametrize(
    ("photos", "landmark_every", "message"),
    [
        (58, 2, "写真 58 枚から、2 枚ごとに 1 枚.*30 枚に足りません.* landmark_every = 1 と書いて"),
        (140, 5, "写真 140 枚から、5 枚ごとに 1 枚.* landmark_every = 2 と書いて"),
        (29, 1, "写真が 29 枚しかありません.*30 枚以上が要ります"),
    ],
)
def test_too_few_landmarks(work_dir: Path, photos: int, landmark_every: int, message: str) -> None:
    """動画の写真を見比べるより前に、気づく。"""
    write_reference(work_dir, photos)
    with pytest.raises(PipelineError, match=message):
        run(work_dir, STAGES, landmark_every)


def test_as_many_landmarks_as_needed(work_dir: Path) -> None:
    write_reference(work_dir, 59)
    # 目印の枚数は足りているので、次に使う、動画から選んだ写真の一覧が無いことで止まる
    with pytest.raises(FileNotFoundError, match="frames.csv"):
        run(work_dir, STAGES, 2)


def test_the_landmarks_are_compared_on_the_device_used_for_the_video(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_unrelated_photos(work_dir)
    write_reference(work_dir, 30)
    matches = work_dir / "house" / "cameras-1" / "matches"
    matches.mkdir(parents=True)
    (matches / "database.db").touch()
    (matches / "device.txt").write_text("cpu", encoding="utf-8")

    def register_landmarks(*given: object) -> None:
        raise ProcessingError(f"{given[-1]} で見比べる")

    monkeypatch.setattr(camera_positions, "register_landmarks", register_landmarks)
    with pytest.raises(ProcessingError, match="cpu で見比べる"):
        run(work_dir, [ALIGN], 1)


def test_a_missing_photo_of_the_reference(work_dir: Path) -> None:
    reference = write_reference(work_dir, 40)
    (reference / "images" / "007.png").unlink()
    with pytest.raises(ProcessingError, match="007.png がありません"):
        run(work_dir, STAGES, 1)
