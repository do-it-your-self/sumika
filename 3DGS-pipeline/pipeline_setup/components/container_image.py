import hashlib
from dataclasses import dataclass
from pathlib import Path

from pipeline_setup.commands import read_output, run
from pipeline_setup.components.component import Component
from pipeline_setup.disk_space import ensure_free_space
from pipeline_setup.locations import get_docker_dir


@dataclass(frozen=True, kw_only=True)
class ContainerImage(Component):
    """Dockerfile から作るイメージ。Docker が管理する場所に入るので、置き場所の指定は効かない。"""

    def image_name(self) -> str:
        """Dockerfile の中身から決まる名前。書き換えると別の名前になり、作り直しになる。"""
        dockerfile = self.definition_dir / "Dockerfile"
        digest = hashlib.sha256(dockerfile.read_bytes()).hexdigest()
        return f"sumika-{self.name}:{digest[:12]}"

    def is_installed(self, install_dir: Path) -> bool:
        return read_output(["docker", "image", "ls", "--quiet", self.image_name()]) != ""

    def install(self, install_dir: Path) -> None:
        ensure_free_space(get_docker_dir(), self.disk_bytes)
        run(["docker", "build", "--tag", self.image_name(), str(self.definition_dir)])
