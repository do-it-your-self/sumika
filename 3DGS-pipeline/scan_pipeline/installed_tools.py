"""pipeline_setup でそろえたソフトの場所。"""

import os
import shutil
from pathlib import Path

from pipeline_setup.catalog import load_components
from pipeline_setup.commands import find_program
from pipeline_setup.components.component import Component
from pipeline_setup.errors import SetupError
from scan_pipeline.errors import PipelineError
from scan_processing.training.restoration import Fixer


class InstalledTools:
    """入っていないものを使おうとすると、入れ方を書いた PipelineError を出す。"""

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

    @property
    def brush(self) -> str:
        return self._find_program("brush", "**", "brush_app")

    @property
    def splat_transform(self) -> str:
        return self._find_program("splat-transform", "node_modules/.bin", "splat-transform")

    @property
    def rendering_python(self) -> str:
        """gsplat の入った環境の Python。"""
        return self._find_program("rendering-env", "*", "python")

    @property
    def segmentation_python(self) -> str:
        """SAM 3 を動かす環境の Python。"""
        return self._find_program("segmentation-env", "*", "python")

    @property
    def sam3_weights(self) -> Path:
        component = self._components["sam3-model"]
        if not component.is_installed(self._install_dir):
            raise self._describe_missing(component)
        return component.folder(self._install_dir)

    @property
    def fixer(self) -> Fixer:
        model, container = (self._components[f"fixer-{part}"] for part in ("model", "container"))
        try:
            docker = find_program("docker")
            missing = [
                component
                for component in (model, container)
                if not component.is_installed(self._install_dir)
            ]
        except SetupError as error:
            raise PipelineError(
                f"Docker を使えません。入っていて、起動しているかを確かめてください\n{error}"
            ) from error
        if missing:
            raise self._describe_missing(missing[0])
        return Fixer(docker, container.image_name(), model.folder(self._install_dir))

    def _find_program(self, component_name: str, folder_pattern: str, program: str) -> str:
        component = self._components[component_name]
        folders = component.folder(self._install_dir).glob(folder_pattern)
        # .exe などの拡張子は OS によって違うので、which に補わせる
        found = shutil.which(program, path=os.pathsep.join(map(str, folders)))
        if found is None or not component.is_installed(self._install_dir):
            raise self._describe_missing(component)
        return found

    def _describe_missing(self, component: Component) -> PipelineError:
        return PipelineError(
            f"{component.name} が入っていません（置き場所は {self._install_dir}）。"
            f"uv run python -m pipeline_setup install {component.name} で入れてください"
        )
