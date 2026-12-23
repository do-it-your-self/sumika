from dataclasses import dataclass
from pathlib import Path

import pytest

from pipeline_setup.components.component import Component
from pipeline_setup.errors import SetupError
from pipeline_setup.installer import install_missing


@dataclass(frozen=True, kw_only=True)
class Recorded(Component):
    """入れた順番を残すだけのもの。"""

    installed: list[str]
    fails: bool = False

    def is_installed(self, install_dir: Path) -> bool:
        return self.name in self.installed

    def install(self, install_dir: Path) -> None:
        if self.fails:
            raise SetupError("入れられない")
        self.installed.append(self.name)


def make_components(installed: list[str], failing: str = "") -> list[Component]:
    return [
        Recorded(
            name=name,
            purpose="",
            download_bytes=0,
            disk_bytes=0,
            installed=installed,
            fails=name == failing,
        )
        for name in ("first", "second", "third")
    ]


def test_installs_only_the_missing_ones_in_order(work_dir):
    installed = ["second"]

    install_missing(make_components(installed), work_dir)

    assert installed == ["second", "first", "third"]


def test_continues_from_the_failed_one_on_the_next_run(work_dir):
    installed = []
    with pytest.raises(SetupError):
        install_missing(make_components(installed, failing="second"), work_dir)
    assert installed == ["first"]

    install_missing(make_components(installed), work_dir)

    assert installed == ["first", "second", "third"]
