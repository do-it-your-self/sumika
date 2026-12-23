from pathlib import Path

import pycolmap
import pytest
from PIL import Image

from scan_pipeline.installed_tools import InstalledTools
from scan_pipeline.settings import load_settings
from scan_pipeline.stages import photo_set
from scan_pipeline.workflow.runner import run_stages
from scan_processing.video.selection import ScoredFrame, write_frame_table
from tests.camera_models import PINHOLE, look_from, make_model
from tests.scan_pipeline.samples import write_settings

[PREPARE] = [stage for stage in photo_set.STAGES if stage.name == "prep_dataset"]


def test_they_are_taken_from_the_repaired_walk_without_the_photos_left_out(
    tools: InstalledTools, work_dir: Path
) -> None:
    # 4 番目の写真が一番くっきりしているが、外す。残りの中では、11 番目が一番くっきりしている
    blurs = {3: 0.01, 10: 0.05}
    frames = [ScoredFrame(number, 0, number / 2, blurs.get(number, 0.1)) for number in range(12)]
    names = [frame.photo_name for frame in frames]
    photos = work_dir / "house" / "frames" / "photos"
    photos.mkdir(parents=True)
    write_frame_table(photos.parent / "frames.csv", frames)
    for name in names:
        Image.new("L", (PINHOLE.width, PINHOLE.height), 128).save(photos / name)
    cameras = work_dir / "house" / "cameras-1"
    for folder, height in (("aligned", 0), ("repaired", 7)):
        (cameras / folder / "model").mkdir(parents=True)
        poses = {name: look_from([0, height, 0]) for name in names}
        make_model(poses).write(cameras / folder / "model")
    (cameras / "left_out.txt").write_text(f"{names[3]}\n{names[4]}\n", encoding="utf-8")

    settings = load_settings(write_settings(work_dir), work_dir, [PREPARE])
    run_stages([PREPARE], settings, tools)

    model = pycolmap.Reconstruction(cameras / "photos" / "sparse" / "0")
    heights = {image.name: image.projection_center()[1] for image in model.images.values()}
    assert heights == {name: pytest.approx(7) for name in [*names[:3], *names[5:]]}
    assert (cameras / "held_out.txt").read_text(encoding="utf-8").split() == [names[10]]
    learned = {path.name for path in (cameras / "training_photos" / "images").iterdir()}
    assert learned == heights.keys() - {names[10]}
