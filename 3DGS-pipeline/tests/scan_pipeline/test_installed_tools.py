import sysconfig
from pathlib import Path

import pytest

from pipeline_setup.catalog import load_components
from pipeline_setup.components.folder_component import MARKER_NAME
from scan_pipeline.errors import PipelineError
from scan_pipeline.installed_tools import InstalledTools

EXE = sysconfig.get_config_var("EXE") or ""


def install_ffmpeg(install_dir: Path) -> Path:
    [component] = [component for component in load_components() if component.name == "ffmpeg"]
    folder = component.folder(install_dir)
    programs = folder / "ffmpeg-build" / "bin"
    programs.mkdir(parents=True)
    for name in ("ffmpeg", "ffprobe"):
        program = programs / f"{name}{EXE}"
        program.touch()
        program.chmod(0o755)
    (folder / MARKER_NAME).write_text(component.definition_id(), encoding="utf-8")
    return folder


def test_finds_the_programs_that_the_setup_installed(work_dir: Path) -> None:
    folder = install_ffmpeg(work_dir)
    tools = InstalledTools(work_dir)
    assert Path(tools.ffmpeg).stem == "ffmpeg"
    assert Path(tools.ffprobe).stem == "ffprobe"
    assert Path(tools.ffprobe).is_relative_to(folder)


def test_tells_how_to_install_what_is_missing(work_dir: Path) -> None:
    with pytest.raises(PipelineError) as error:
        _ = InstalledTools(work_dir).ffmpeg
    assert str(work_dir) in str(error.value)
    assert "python -m pipeline_setup install ffmpeg" in str(error.value)


def test_a_program_of_another_definition_is_not_used(work_dir: Path) -> None:
    folder = install_ffmpeg(work_dir)
    (folder / MARKER_NAME).write_text("old", encoding="utf-8")
    with pytest.raises(PipelineError):
        _ = InstalledTools(work_dir).ffmpeg
