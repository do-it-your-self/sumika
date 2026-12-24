import logging
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from scan_pipeline.stages import STAGES
from scan_pipeline.stages.camera_positions import MatchParams
from scan_pipeline.workflow.gpu_lock import hold_gpu
from scan_processing.cameras.matching import Device


def test_the_stages_that_compare_photos_or_use_splats_take_turns() -> None:
    names = [stage.name for stage in STAGES if stage.uses_gpu is not None]
    cameras = ["colmap_match", "align_reference", "repair_register"]
    training = ["train_r1", "eye_views", "fixer", "train_r2", "evaluate"]
    assert names == [*cameras, *training, "web_build", "sam3", "refine_openings"]


@pytest.mark.parametrize("device", Device)
def test_a_scan_that_compares_photos_on_the_cpu_does_not_wait(
    work_dir: Path, device: Device
) -> None:
    (work_dir / "matches").mkdir()
    (work_dir / "matches" / "device.txt").write_text(device, encoding="utf-8")
    folders = SimpleNamespace(cameras=work_dir)
    work = SimpleNamespace(params=MatchParams(device=device), folders=folders)
    stages = [stage for stage in STAGES if stage.name in ("colmap_match", "align_reference")]
    assert {stage.uses_gpu(work) for stage in stages} == {device is Device.GPU}


@pytest.mark.usefixtures("own_gpu_lock")
def test_waits_for_another_scan_that_uses_the_gpu(caplog: pytest.LogCaptureFixture) -> None:
    order = []
    held = threading.Event()

    def use_in_another_scan() -> None:
        with hold_gpu():
            held.set()
            time.sleep(0.2)
            order.append("ほかのスキャンが使い終わった")

    other = threading.Thread(target=use_in_another_scan)
    other.start()
    held.wait()
    with caplog.at_level(logging.INFO, logger="scan_pipeline"), hold_gpu():
        order.append("使い始めた")
    other.join()
    assert order == ["ほかのスキャンが使い終わった", "使い始めた"]
    assert "終わるのを待ちます" in caplog.text
