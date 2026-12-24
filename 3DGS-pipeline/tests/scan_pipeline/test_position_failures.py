"""撮影位置を求められないときに、何を直せばよいかを伝えることのテスト。"""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

from scan_pipeline.errors import PipelineError
from scan_pipeline.installed_tools import InstalledTools
from scan_pipeline.settings import load_settings
from scan_pipeline.stages.camera_positions import STAGES
from scan_pipeline.workflow.runner import run_stages
from scan_processing.errors import ProcessingError, ProgramFailed
from scan_processing.video.selection import ScoredFrame, write_frame_table
from tests.camera_models import PINHOLE, look_from, make_model
from tests.scan_pipeline.samples import write_settings

[MATCH, SOLVE, ALIGN] = STAGES
FAKE_TOOLS = SimpleNamespace(colmap="colmap")


def write_unrelated_photos(work_dir: Path) -> None:
    """動画から選んだ、同じ所が 1 つも写っていない写真。"""
    photos = work_dir / "house" / "frames" / "photos"
    photos.mkdir(parents=True)
    frames = [ScoredFrame(number, 0, number, 0.1) for number in range(3)]
    write_frame_table(photos.parent / "frames.csv", frames)
    for seed, frame in enumerate(frames):
        blocks = np.random.default_rng(seed).integers(0, 256, (24, 32), np.uint8)
        photo = Image.fromarray(blocks).resize((640, 480), Image.Resampling.NEAREST)
        photo.save(photos / frame.photo_name)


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


def test_photos_that_have_nothing_in_common(tools: InstalledTools, work_dir: Path) -> None:
    write_unrelated_photos(work_dir)
    stages = [MATCH, SOLVE]
    with pytest.raises(ProgramFailed, match=r"\[stages.colmap_match\] の focal_ratio が"):
        run_stages(stages, load_settings(write_settings(work_dir), work_dir, stages), tools)


def align(work_dir: Path, landmark_every: int) -> None:
    text = f"[stages.align_reference]\nlandmark_every = {landmark_every}"
    run_stages(
        [ALIGN], load_settings(write_settings(work_dir, text), work_dir, [ALIGN]), FAKE_TOOLS
    )


@pytest.mark.parametrize(
    ("photos", "landmark_every", "message"),
    [
        (58, 2, "写真 58 枚から、2 枚ごとに 1 枚.*30 枚に足りません.* landmark_every = 1 と書いて"),
        (140, 5, "写真 140 枚から、5 枚ごとに 1 枚.* landmark_every = 2 と書いて"),
        (29, 1, "写真が 29 枚しかありません.*30 枚以上が要ります"),
    ],
)
def test_too_few_landmarks(work_dir: Path, photos: int, landmark_every: int, message: str) -> None:
    write_reference(work_dir, photos)
    with pytest.raises(PipelineError, match=message):
        align(work_dir, landmark_every)


def test_as_many_landmarks_as_needed(work_dir: Path) -> None:
    write_reference(work_dir, 59)
    # 目印の枚数は足りているので、次に使う、動画から選んだ写真の一覧が無いことで止まる
    with pytest.raises(FileNotFoundError, match="frames.csv"):
        align(work_dir, 2)


def test_a_missing_photo_of_the_reference(work_dir: Path) -> None:
    reference = write_reference(work_dir, 40)
    (reference / "images" / "007.png").unlink()
    with pytest.raises(ProcessingError, match="007.png がありません"):
        align(work_dir, 1)
