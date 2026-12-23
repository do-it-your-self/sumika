from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from pipeline_setup.locations import DEPENDENCIES_DIR


@dataclass(frozen=True, kw_only=True)
class Component(ABC):
    """そろえるもの 1 つ分。項目の意味は dependencies/components.toml に書いてある。"""

    name: str
    purpose: str
    download_bytes: int
    disk_bytes: int
    preparation: str = ""

    @property
    def definition_dir(self) -> Path:
        return DEPENDENCIES_DIR / self.name

    @abstractmethod
    def is_installed(self, install_dir: Path) -> bool:
        """今の定義のとおりのものが、もう入っているか。"""

    @abstractmethod
    def install(self, install_dir: Path) -> None:
        """入れる。続けられないときは SetupError を出す。"""
