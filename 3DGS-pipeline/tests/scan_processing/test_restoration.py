from pathlib import Path

import pytest

from scan_processing.errors import ProcessingError
from scan_processing.training import restoration
from scan_processing.training.restoration import Fixer, restore_pictures

FIXER = Fixer("docker", "fixer:1", Path("weights"))
REMOVE = ["docker", "rm", "--force", "sumika-fixer"]


def test_only_the_output_can_be_written_from_the_container(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    commands = []
    monkeypatch.setattr(restoration, "run_program", commands.append)
    restore_pictures(FIXER, work_dir / "pictures", work_dir / "restored")
    before, run, after = commands
    assert before == after == REMOVE
    assert (work_dir / "restored").is_dir()
    places = [run[index + 1] for index, word in enumerate(run) if word == "--volume"]
    assert places == [
        "weights:/work/models:ro",
        f"{work_dir / 'pictures'}:/work/input:ro",
        f"{work_dir / 'restored'}:/work/output",
    ]
    assert run[run.index("--name") + 1] == "sumika-fixer"
    assert run.index("--gpus") < run.index("fixer:1") < run.index("--timestep")


def test_the_container_does_not_stay_after_a_failure(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    commands = []

    def run(command: list[str]) -> None:
        commands.append(command)
        if command != REMOVE:
            raise ProcessingError("失敗")

    monkeypatch.setattr(restoration, "run_program", run)
    with pytest.raises(ProcessingError, match="失敗"):
        restore_pictures(FIXER, work_dir / "pictures", work_dir / "restored")
    assert commands[-1] == REMOVE
