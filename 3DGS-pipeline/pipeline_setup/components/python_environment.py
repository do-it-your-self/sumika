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

    def fill(self, folder: Path) -> None:
        # uv はキャッシュから環境へハードリンクを張る。別のドライブにあると張れず、
        # 数 GB が二重に置かれるので、同じ置き場所にする。環境ができたら要らない。
        cache_dir = folder.with_name(f"{folder.name}-uv-cache")
        environment = dict(os.environ)
        # このセットアップ自身の環境を指しているので、渡さない
        environment.pop("VIRTUAL_ENV", None)
        environment["UV_PROJECT_ENVIRONMENT"] = str(folder)
        environment["UV_CACHE_DIR"] = str(cache_dir)
        run(["uv", "sync", "--locked"], directory=self.definition_dir, environment=environment)
        shutil.rmtree(cache_dir, ignore_errors=True)
