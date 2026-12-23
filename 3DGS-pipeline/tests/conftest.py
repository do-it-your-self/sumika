import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from pipeline_setup.locations import get_install_dir
from scan_pipeline.errors import PipelineError
from scan_pipeline.installed_tools import InstalledTools
from tests.numbered_video import write_video


@pytest.fixture
def work_dir() -> Iterator[Path]:
    """テストごとに作り、終わったら消すフォルダー。"""
    with tempfile.TemporaryDirectory() as directory:
        yield Path(directory).resolve()


@pytest.fixture(scope="session")
def tools() -> InstalledTools:
    """そろえたソフト。入っていない PC では、これを使うテストを飛ばす。"""
    tools = InstalledTools(get_install_dir())
    try:
        _ = tools.ffmpeg, tools.colmap
    except PipelineError as error:
        pytest.skip(str(error))
    return tools


@pytest.fixture
def make_video(tools: InstalledTools, work_dir: Path) -> Callable[..., Path]:
    def make(name: str, frames: int, **details) -> Path:
        path = work_dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        write_video(tools.ffmpeg, path, frames, **details)
        return path

    return make
