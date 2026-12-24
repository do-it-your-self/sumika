import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from pipeline_setup.catalog import load_components
from pipeline_setup.locations import get_install_dir
from scan_pipeline.installed_tools import InstalledTools
from tests.numbered_video import write_video

USED_IN_TESTS = (
    "ffmpeg",
    "colmap",
    "brush",
    "splat-transform",
    "rendering-env",
    "segmentation-env",
    "sam3-model",
)


@pytest.fixture
def work_dir() -> Iterator[Path]:
    """テストごとに作り、終わったら消すフォルダー。"""
    with tempfile.TemporaryDirectory() as directory:
        yield Path(directory).resolve()


@pytest.fixture(scope="session")
def tools() -> InstalledTools:
    """そろえたソフト。入っていない PC では、これを使うテストを飛ばす。"""
    install_dir = get_install_dir()
    for component in load_components():
        if component.name in USED_IN_TESTS and not component.is_installed(install_dir):
            pytest.skip(f"{component.name} が {install_dir} に入っていません")
    tools = InstalledTools(install_dir)
    # 入っているのに見つからなければ、探す場所が間違っているので、飛ばさずに落とす
    _ = tools.ffmpeg, tools.ffprobe, tools.colmap
    _ = tools.brush, tools.splat_transform, tools.rendering_python, tools.segmentation_python
    return tools


@pytest.fixture
def make_video(tools: InstalledTools, work_dir: Path) -> Callable[..., Path]:
    def make(name: str, frames: int, **details) -> Path:
        path = work_dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        write_video(tools.ffmpeg, path, frames, **details)
        return path

    return make
