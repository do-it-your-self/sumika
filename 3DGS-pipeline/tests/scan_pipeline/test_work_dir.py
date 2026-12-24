from pathlib import Path

import pytest

from pipeline_setup.locations import PIPELINE_DIR
from scan_pipeline.locations import WORK_DIR_VARIABLE, folders_before, get_work_dir


def test_the_work_folder_can_be_moved(work_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(WORK_DIR_VARIABLE, str(work_dir))
    assert get_work_dir() == work_dir


def test_the_work_folder_is_in_the_repository_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(WORK_DIR_VARIABLE, raising=False)
    assert get_work_dir() == PIPELINE_DIR.parent / "scan-work"


def test_knows_which_folders_a_stage_builds_on() -> None:
    assert folders_before("frames") == []
    assert folders_before("version") == ["frames", "cameras", "training"]
