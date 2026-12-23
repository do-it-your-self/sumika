import shutil
from abc import abstractmethod
from dataclasses import dataclass
from pathlib import Path

from pipeline_setup.components.component import Component
from pipeline_setup.errors import SetupError
from pipeline_setup.sizes import gigabytes

MARKER_NAME = ".installed"
# 展開する前の圧縮ファイルなど、入れている間だけ使う分
WORKING_BYTES = 1_000_000_000


@dataclass(frozen=True, kw_only=True)
class FolderComponent(Component):
    """置き場所の下に、自分のフォルダーを作るもの。

    最後まで入ったフォルダーには、どの定義から入れたかを書いた印のファイルを置く。
    印が無いか、今の定義と違うときは、入っていないものとして扱う。
    """

    def folder(self, install_dir: Path) -> Path:
        return install_dir / self.name

    @abstractmethod
    def definition_id(self) -> str:
        """定義を変えると変わる値。"""

    @abstractmethod
    def fill(self, folder: Path) -> None:
        """フォルダーの中身を入れる。途中で止まったフォルダーに、もう一度入れることもある。"""

    def is_installed(self, install_dir: Path) -> bool:
        definition_id = self.definition_id()
        marker = self.folder(install_dir) / MARKER_NAME
        return marker.is_file() and marker.read_text(encoding="utf-8") == definition_id

    def install(self, install_dir: Path) -> None:
        folder = self.folder(install_dir)
        folder.mkdir(parents=True, exist_ok=True)
        self._ensure_free_space(folder)
        self.fill(folder)
        (folder / MARKER_NAME).write_text(self.definition_id(), encoding="utf-8")

    def _ensure_free_space(self, folder: Path) -> None:
        needed = self.disk_bytes + WORKING_BYTES
        free = shutil.disk_usage(folder).free
        if free < needed:
            raise SetupError(
                f"{folder} の空きが足りません"
                f"（要る空き {gigabytes(needed)}、今の空き {gigabytes(free)}）"
            )
