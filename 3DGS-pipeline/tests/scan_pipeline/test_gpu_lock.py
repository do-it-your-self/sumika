import logging
import threading
import time
from pathlib import Path

import pytest

from scan_pipeline.stages import STAGES
from scan_pipeline.workflow import gpu_lock
from scan_pipeline.workflow.gpu_lock import hold_gpu


def test_the_stages_that_compare_photos_take_turns() -> None:
    names = [stage.name for stage in STAGES if stage.uses_gpu]
    assert names == ["colmap_match", "align_reference", "repair_register"]


def test_waits_for_another_scan_that_uses_the_gpu(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(gpu_lock, "LOCK_FILE", work_dir / "gpu.lock")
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
