"""途中で止まった工程を、続きから流す。"""

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pycolmap
import pytest
from PIL import Image

from scan_pipeline.records import stage_runs
from scan_pipeline.settings import load_settings
from scan_pipeline.stages import camera_positions
from scan_pipeline.workflow.runner import run_stages
from scan_pipeline.workflow.stage import StageWork
from scan_processing.cameras import matching, reconstruction
from scan_processing.errors import ProcessingError
from scan_processing.video.selection import ScoredFrame, write_frame_table
from tests.camera_models import look_from, make_model
from tests.scan_pipeline.samples import SampleScan, write_settings


def leave_a_half_result(scan: SampleScan, resumable: bool = True) -> list[bool]:
    """locate を、途中の結果を残す工程に替える。始めるたびに、それが残っていたかを足していく。"""
    found = []
    locate = scan.stages[1]

    def run(work: StageWork) -> str:
        output = work.folders.get("cameras") / "locate.txt"
        found.append(output.exists())
        output.write_text("途中", encoding="utf-8")
        return locate.run(work)

    scan.stages[1] = replace(locate, resumable=resumable, run=run)
    return found


def stop_halfway(scan: SampleScan) -> None:
    scan.failures["locate"] = ProcessingError("途中で止まりました")
    with pytest.raises(ProcessingError):
        scan.run()


def test_continues_every_time_it_stops(scan: SampleScan) -> None:
    found = leave_a_half_result(scan)
    stop_halfway(scan)
    stop_halfway(scan)
    assert scan.run() == ["locate", "train", "label"]
    assert found == [False, True, True]


def test_a_stage_that_cannot_continue_starts_over(scan: SampleScan) -> None:
    found = leave_a_half_result(scan, resumable=False)
    stop_halfway(scan)
    scan.run()
    assert found == [False, False]


@pytest.mark.parametrize(
    ("text", "rerun_from"),
    [("[stages.locate]\nsize = 2", None), ("", "locate"), ("", "choose")],
    ids=["設定が変わった", "初めから流すように言われた", "前の工程が流し直された"],
)
def test_starts_over_when_the_half_result_is_not_wanted(
    scan: SampleScan, text: str, rerun_from: str | None
) -> None:
    found = leave_a_half_result(scan)
    stop_halfway(scan)
    scan.run(text, rerun_from)
    assert found == [False, False]


def test_a_finished_result_is_not_continued(scan: SampleScan) -> None:
    found = leave_a_half_result(scan)
    scan.run()
    scan.run(rerun_from="choose")
    assert found == [False, False]


def test_the_rest_of_a_finished_result_is_not_continued(scan: SampleScan) -> None:
    found = leave_a_half_result(scan)
    # もう 1 つの出力が無くなっているので、流し直しになる
    scan.stages[1] = replace(scan.stages[1], outputs=("locate.txt", "lost.txt"))
    scan.run()
    scan.run()
    assert found == [False, False]


def test_starts_over_when_the_earlier_result_was_not_removed_completely(scan: SampleScan) -> None:
    found = leave_a_half_result(scan)
    stop_halfway(scan)
    cut_off = scan.runs_of("cameras-1")[-1].model_copy(update={"cleared": False})
    stage_runs(scan.work_dir / "house" / "cameras-1").append(cut_off)
    scan.run()
    assert found == [False, False]


@pytest.mark.usefixtures("own_gpu_lock")
def test_photos_that_were_compared_and_placed_are_not_done_again(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """対応付けの途中と、撮影位置の計算の途中で、1 回ずつ止まる。"""
    frames = [ScoredFrame(number, 0, number / 2, 0.1) for number in range(4)]
    photos = work_dir / "house" / "frames" / "photos"
    photos.mkdir(parents=True)
    write_frame_table(photos.parent / "frames.csv", frames)
    for frame in frames:
        Image.new("L", (64, 48)).save(photos / frame.photo_name)
    names = [frame.photo_name for frame in frames]
    poses = {name: look_from([0.1 * step, 0, 0]) for step, name in enumerate(names)}
    model = make_model(poses, points_seen=dict.fromkeys(names, 100))
    commands = []

    def run_colmap(_colmap: str, command: str, options: dict[str, Any]) -> None:
        commands.append(command)
        if command in ("matches_importer", "mapper") and commands.count(command) == 1:
            raise ProcessingError("途中で止まりました")
        if command == "feature_extractor":
            pycolmap.Database.open(options["database_path"]).close()
        if command == "global_mapper":
            (options["output_path"] / "0").mkdir()
            model.write(options["output_path"] / "0")
        if command == "mapper":
            model.write(options["output_path"])

    monkeypatch.setattr(matching, "run_colmap", run_colmap)
    monkeypatch.setattr(reconstruction, "run_colmap", run_colmap)
    stages = camera_positions.STAGES[:2]
    settings = load_settings(write_settings(work_dir), work_dir, stages)
    for _ in range(2):
        with pytest.raises(ProcessingError):
            run_stages(stages, settings, SimpleNamespace(colmap="colmap"))
    run_stages(stages, settings, SimpleNamespace(colmap="colmap"))
    assert commands == [
        "feature_extractor",
        *["matches_importer"] * 2,
        "global_mapper",
        *["mapper"] * 2,
    ]
