from collections.abc import Iterator
from pathlib import Path

import pytest

from scan_pipeline.workflow.stage_log import LOGGERS
from tests.scan_pipeline.samples import SampleScan


@pytest.fixture
def scan(work_dir: Path) -> SampleScan:
    return SampleScan(work_dir)


@pytest.fixture(autouse=True)
def _restore_loggers() -> Iterator[None]:
    before = [(logger, logger.level, list(logger.handlers)) for logger in LOGGERS]
    yield
    for logger, level, handlers in before:
        logger.setLevel(level)
        logger.handlers = handlers
