import platform
import shutil
from dataclasses import dataclass
from pathlib import Path

from pipeline_setup.components.folder_component import FolderComponent
from pipeline_setup.download import download_verified
from pipeline_setup.errors import SetupError


@dataclass(frozen=True, kw_only=True)
class Archive(FolderComponent):
    """配布されている圧縮ファイルを展開して使うソフト。"""

    version: str
    distributions: dict[str, dict[str, str]]

    def folder(self, install_dir: Path) -> Path:
        return install_dir / f"{self.name}-{self.version}"

    def definition_id(self) -> str:
        return self._distribution()["sha256"]

    def fill(self, folder: Path) -> None:
        # 同じバージョンのまま配布されているファイルを替えたときに、前の中身を混ぜない
        shutil.rmtree(folder)
        folder.mkdir()
        distribution = self._distribution()
        url = distribution["url"]
        archive = folder / url.rsplit("/", maxsplit=1)[-1]
        download_verified(url, distribution["sha256"], archive)
        shutil.unpack_archive(archive, folder)
        archive.unlink()

    def _distribution(self) -> dict[str, str]:
        system = platform.system().lower()
        if system not in self.distributions:
            raise SetupError(
                f"{self.name} の {system} 用の入手元が dependencies/components.toml にありません"
            )
        return self.distributions[system]
