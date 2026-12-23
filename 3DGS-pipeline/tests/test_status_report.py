from dataclasses import dataclass
from pathlib import Path

from pipeline_setup.components.component import Component
from pipeline_setup.errors import SetupError
from pipeline_setup.status_report import print_status


@dataclass(frozen=True, kw_only=True)
class Fixed(Component):
    """入っているかどうかを決めておくもの。None のときは調べられない。"""

    installed: bool | None

    def is_installed(self, install_dir: Path) -> bool:
        if self.installed is None:
            raise SetupError("Docker に接続できない")
        return self.installed

    def install(self, install_dir: Path) -> None:
        raise AssertionError("一覧を出すだけなので、入れない")


def make_component(name: str, installed: bool | None) -> Component:
    return Fixed(
        name=name,
        purpose=f"{name} の用途",
        download_bytes=1_000_000_000,
        disk_bytes=2_000_000_000,
        preparation=f"{name} の準備",
        installed=installed,
    )


def test_counts_what_cannot_be_checked_as_remaining(capsys, work_dir):
    components = [
        make_component("done", True),
        make_component("missing", False),
        make_component("unknown", None),
    ]

    print_status(components, work_dir)

    output = capsys.readouterr().out
    rows = {line.split()[1]: line.split() for line in output.splitlines() if "の用途" in line}
    assert [rows[name][0] for name in ("done", "missing", "unknown")] == ["済み", "まだ", "不明"]
    assert rows["unknown"][2:] == ["1.0", "GB", "2.0", "GB", "unknown", "の用途"]
    assert "ダウンロード 2.0 GB、ディスク 4.0 GB" in output
    assert "Docker に接続できない" in output
    assert "missing の準備" in output
    assert "unknown の準備" in output
    assert "done の準備" not in output
