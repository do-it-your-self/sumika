import hashlib
import shutil
from dataclasses import dataclass
from pathlib import Path

from pipeline_setup.commands import run
from pipeline_setup.components.folder_component import FolderComponent


@dataclass(frozen=True, kw_only=True)
class NodeProject(FolderComponent):
    """npm で入れるコマンド。"""

    def definition_id(self) -> str:
        lock = self.definition_dir / "package-lock.json"
        return hashlib.sha256(lock.read_bytes()).hexdigest()

    def fill(self, folder: Path) -> None:
        for file_name in ("package.json", "package-lock.json"):
            shutil.copyfile(self.definition_dir / file_name, folder / file_name)
        # engine-strict を付けると、Node.js のバージョンが古いときに止まる
        run(["npm", "ci", "--engine-strict", "--no-audit", "--no-fund"], directory=folder)
