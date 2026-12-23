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
    failure: Exception | None = None

    def is_installed(self, install_dir: Path) -> bool:
        return self.name in self.installed

    def install(self, install_dir: Path) -> None:
        if self.failure:
            raise self.failure
        self.installed.append(self.name)


def make_components(
    installed: list[str], failures: dict[str, Exception] | None = None
) -> list[Component]:
    failures = failures or {}
    return [
        Recorded(
            name=name,
            purpose="",
            download_bytes=0,
            disk_bytes=0,
            installed=installed,
            failure=failures.get(name),
        )
        for name in ("first", "second", "third")
    ]


def test_installs_only_the_missing_ones_in_order(work_dir):
    installed = ["second"]

    install_missing(make_components(installed), work_dir)

    assert installed == ["second", "first", "third"]


def test_installs_the_rest_and_then_reports_every_failure(work_dir):
    installed = []
    failures = {"first": SetupError("Docker が動いていない"), "second": OSError("ディスクの失敗")}

    with pytest.raises(SetupError) as raised:
        install_missing(make_components(installed, failures), work_dir)

    assert installed == ["third"]
    assert "first: Docker が動いていない" in str(raised.value)
    assert "second: ディスクの失敗" in str(raised.value)


def test_installs_only_the_failed_one_on_the_next_run(work_dir):
    installed = []
    with pytest.raises(SetupError):
        install_missing(make_components(installed, {"second": SetupError("")}), work_dir)

    install_missing(make_components(installed), work_dir)

    assert installed == ["first", "third", "second"]


def test_stops_when_the_install_dir_cannot_be_made(work_dir):
    file = work_dir / "file"
    file.touch()
    installed = []

    with pytest.raises(SetupError, match="作れません"):
        install_missing(make_components(installed), file / "installed")

    assert installed == []
