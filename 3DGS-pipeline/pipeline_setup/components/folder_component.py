from abc import abstractmethod
from dataclasses import dataclass
from pathlib import Path

from pipeline_setup.components.component import Component
from pipeline_setup.disk_space import ensure_free_space

MARKER_NAME = ".installed"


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

    def reusable_bytes(self, folder: Path) -> int:
        """途中で止まる前に取った分のうち、もう一度取らずに使える大きさ。"""
        return 0

    def is_installed(self, install_dir: Path) -> bool:
        definition_id = self.definition_id()
        marker = self.folder(install_dir) / MARKER_NAME
        return marker.is_file() and marker.read_text(encoding="utf-8") == definition_id

    def install(self, install_dir: Path) -> None:
        folder = self.folder(install_dir)
        folder.mkdir(parents=True, exist_ok=True)
        ensure_free_space(folder, self.disk_bytes - self.reusable_bytes(folder))
        marker = folder / MARKER_NAME
        # 前の印を残すと、入れ直しが途中で止まったあとに定義を戻したときに、入っていると扱う
        marker.unlink(missing_ok=True)
        self.fill(folder)
        marker.write_text(self.definition_id(), encoding="utf-8")
