import hashlib
import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from pipeline_setup.commands import run
from pipeline_setup.components.folder_component import FolderComponent


@dataclass(frozen=True, kw_only=True)
class PythonEnvironment(FolderComponent):
    """uv で作る Python の環境。"""

    def definition_id(self) -> str:
        lock = self.definition_dir / "uv.lock"
        return hashlib.sha256(lock.read_bytes()).hexdigest()

    def install(self, install_dir: Path) -> None:
        # 途中まで展開したものを、uv は使い回さない。残すと、その分だけ空きが減る
        for unfinished in _cache_dir(self.folder(install_dir)).glob(".tmp*"):
            shutil.rmtree(unfinished, ignore_errors=True)
        super().install(install_dir)

    def reusable_bytes(self, folder: Path) -> int:
        # uv は、展開まで終わったパッケージを archive-v* に置く
        files = _cache_dir(folder).glob("archive-v*/**/*")
        return sum(file.stat().st_size for file in files if file.is_file())

    def fill(self, folder: Path) -> None:
        cache_dir = _cache_dir(folder)
        environment = dict(os.environ)
        # このセットアップ自身の環境を指しているので、渡さない
        environment.pop("VIRTUAL_ENV", None)
        environment["UV_PROJECT_ENVIRONMENT"] = str(folder)
        environment["UV_CACHE_DIR"] = str(cache_dir)
        run(["uv", "sync", "--locked"], directory=self.definition_dir, environment=environment)
        shutil.rmtree(cache_dir, ignore_errors=True)


def _cache_dir(folder: Path) -> Path:
    """uv のキャッシュの場所。環境ができたら消す。

    uv はキャッシュから環境へハードリンクを張る。別のドライブにあると張れず、
    数 GB が二重に置かれるので、環境の隣に置く。
    """
    return folder.with_name(f"{folder.name}-uv-cache")
