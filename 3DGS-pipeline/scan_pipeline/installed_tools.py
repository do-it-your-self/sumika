"""pipeline_setup でそろえたソフトの場所。"""

import os
import shutil
from pathlib import Path

from pipeline_setup.catalog import load_components
from scan_pipeline.errors import PipelineError


class InstalledTools:
    def __init__(self, install_dir: Path):
        self._install_dir = install_dir
        self._components = {component.name: component for component in load_components()}

    @property
    def ffmpeg(self) -> str:
        return self._find_program("ffmpeg", "*/bin", "ffmpeg")

    @property
    def ffprobe(self) -> str:
        return self._find_program("ffmpeg", "*/bin", "ffprobe")

    @property
    def colmap(self) -> str:
        return self._find_program("colmap", "bin", "colmap")

    def _find_program(self, component_name: str, folder_pattern: str, program: str) -> str:
        component = self._components[component_name]
        folders = component.folder(self._install_dir).glob(folder_pattern)
        # .exe などの拡張子は OS によって違うので、which に補わせる
        found = shutil.which(program, path=os.pathsep.join(map(str, folders)))
        if found is None or not component.is_installed(self._install_dir):
            raise PipelineError(
                f"{component_name} が {self._install_dir} に入っていません。"
                f"uv run python -m pipeline_setup install {component_name} で入れてください"
            )
        return found
