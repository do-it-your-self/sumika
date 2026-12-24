from collections.abc import Iterator
from pathlib import Path

import pytest

from scan_pipeline.workflow import gpu_lock
from scan_pipeline.workflow.stage_log import LOGGERS
from tests.scan_pipeline.samples import SampleScan


@pytest.fixture
def scan(work_dir: Path) -> SampleScan:
    return SampleScan(work_dir)


@pytest.fixture
def own_gpu_lock(work_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """GPU を使わないテストは、この PC で流しているスキャンを待たない。"""
    monkeypatch.setattr(gpu_lock, "LOCK_FILE", work_dir / "gpu.lock")


@pytest.fixture(autouse=True)
def _restore_loggers() -> Iterator[None]:
    before = [(logger, logger.level, list(logger.handlers)) for logger in LOGGERS]
    yield
    for logger, level, handlers in before:
        logger.setLevel(level)
        logger.handlers = handlers
