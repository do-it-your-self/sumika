import sysconfig
from pathlib import Path

import pytest

from pipeline_setup.catalog import load_components
from pipeline_setup.components import container_image
from pipeline_setup.components.folder_component import MARKER_NAME
from pipeline_setup.errors import SetupError
from scan_pipeline import installed_tools
from scan_pipeline.errors import PipelineError
from scan_pipeline.installed_tools import InstalledTools

EXE = sysconfig.get_config_var("EXE") or ""


def install(install_dir: Path, name: str, *programs: str) -> Path:
    """入ったことにして、そのフォルダーを返す。programs は、フォルダーの中のソフトの場所。"""
    [component] = [component for component in load_components() if component.name == name]
    folder = component.folder(install_dir)
    for program in programs:
        path = folder / f"{program}{EXE}"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
        path.chmod(0o755)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / MARKER_NAME).write_text(component.definition_id(), encoding="utf-8")
    return folder


@pytest.mark.parametrize(
    ("tool", "component", "program"),
    [
        ("ffmpeg", "ffmpeg", "ffmpeg-build/bin/ffmpeg"),
        ("ffprobe", "ffmpeg", "ffmpeg-build/bin/ffprobe"),
        ("colmap", "colmap", "bin/colmap"),
        ("brush", "brush", "brush_app"),
        ("brush", "brush", "brush-app-linux/brush_app"),
        ("splat_transform", "splat-transform", "node_modules/.bin/splat-transform"),
        ("rendering_python", "rendering-env", "Scripts/python"),
        ("rendering_python", "rendering-env", "bin/python"),
        ("segmentation_python", "segmentation-env", "Scripts/python"),
    ],
)
def test_finds_the_programs_that_the_setup_installed(
    work_dir: Path, tool: str, component: str, program: str
) -> None:
    folder = install(work_dir, component, program)
    assert Path(getattr(InstalledTools(work_dir), tool)).with_suffix("") == folder / program


def test_tells_how_to_install_what_is_missing(work_dir: Path) -> None:
    with pytest.raises(PipelineError) as error:
        _ = InstalledTools(work_dir).ffmpeg
    assert str(work_dir) in str(error.value)
    assert "python -m pipeline_setup install ffmpeg" in str(error.value)


def test_finds_the_weights_of_the_segmentation_model(work_dir: Path) -> None:
    with pytest.raises(PipelineError, match="pipeline_setup install sam3-model"):
        _ = InstalledTools(work_dir).sam3_weights
    folder = install(work_dir, "sam3-model")
    assert InstalledTools(work_dir).sam3_weights == folder


def test_a_program_of_another_definition_is_not_used(work_dir: Path) -> None:
    folder = install(work_dir, "ffmpeg", "ffmpeg-build/bin/ffmpeg")
    (folder / MARKER_NAME).write_text("old", encoding="utf-8")
    with pytest.raises(PipelineError):
        _ = InstalledTools(work_dir).ffmpeg


class FakeDocker:
    """入れてあるイメージの名前だけを答える。"""

    def __init__(self) -> None:
        self.images: list[str] = []
        self.failure: SetupError | None = None

    def read_output(self, command: list[str]) -> str:
        if self.failure is not None:
            raise self.failure
        return "\n".join(name for name in self.images if name == command[-1])


@pytest.fixture
def docker(monkeypatch: pytest.MonkeyPatch) -> FakeDocker:
    docker = FakeDocker()
    monkeypatch.setattr(container_image, "read_output", docker.read_output)
    monkeypatch.setattr(installed_tools, "find_program", lambda name: f"/bin/{name}")
    [container] = [
        component for component in load_components() if component.name == "fixer-container"
    ]
    docker.images.append(container.image_name())
    return docker


def test_finds_the_fixer_and_its_weights(work_dir: Path, docker: FakeDocker) -> None:
    folder = install(work_dir, "fixer-model")
    fixer = InstalledTools(work_dir).fixer
    assert (fixer.docker, fixer.image, fixer.weights) == ("/bin/docker", *docker.images, folder)


def test_tells_which_part_of_the_fixer_is_missing(work_dir: Path, docker: FakeDocker) -> None:
    with pytest.raises(PipelineError, match="pipeline_setup install fixer-model"):
        _ = InstalledTools(work_dir).fixer
    install(work_dir, "fixer-model")
    docker.images.clear()
    with pytest.raises(PipelineError, match="pipeline_setup install fixer-container"):
        _ = InstalledTools(work_dir).fixer


def test_tells_that_docker_is_not_running(work_dir: Path, docker: FakeDocker) -> None:
    install(work_dir, "fixer-model")
    docker.failure = SetupError("failed to connect to the docker API")
    with pytest.raises(PipelineError, match="Docker を使えません.*起動しているか") as error:
        _ = InstalledTools(work_dir).fixer
    assert "failed to connect to the docker API" in str(error.value)
